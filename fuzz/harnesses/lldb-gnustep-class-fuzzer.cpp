//===-- lldb-gnustep-class-fuzzer.cpp -------------------------------------===//
//
// Part of the LLVM Project, under the Apache License v2.0 with LLVM Exceptions.
// See https://llvm.org/LICENSE.txt for license information.
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
//
//===----------------------------------------------------------------------===//
//
// Fuzzes GNUstepObjCClassDescriptor's readers of libobjc2 class metadata:
// the class structure, its ivar and method lists, its metaclass and its
// superclass chain. The fuzz input is the inferior's memory.
//
// Input: byte 0 picks the data model (low 2 bits) and whether the class
// address may be unaligned (bit 7); bytes 1-2 are the class's offset into
// memory; the rest is the memory, mapped at g_base_addr.
//
//===----------------------------------------------------------------------===//

#include "Plugins/LanguageRuntime/ObjC/GNUstepObjCRuntime/GNUstepObjCClassDescriptor.h"
#include "Plugins/Platform/Linux/PlatformLinux.h"
#include "Plugins/Platform/Windows/PlatformWindows.h"
#include "lldb/Core/Debugger.h"
#include "lldb/Host/FileSystem.h"
#include "lldb/Host/HostInfo.h"
#include "lldb/Target/Process.h"
#include "lldb/Target/Target.h"
#include "lldb/Utility/ArchSpec.h"
#include "lldb/Utility/Listener.h"

#include <algorithm>
#include <cstring>
#include <memory>
#include <vector>

using namespace lldb;
using namespace lldb_private;

namespace {
constexpr addr_t g_base_addr = 0x100000;
constexpr size_t g_size = 0x2000;

/// Serves reads from the fuzz input, mapped at g_base_addr. Reads outside it
/// fail, as reads of unmapped inferior memory do.
class FakeProcess : public Process {
public:
  FakeProcess(TargetSP target_sp, ListenerSP listener_sp)
      : Process(target_sp, listener_sp), m_memory(g_size, 0) {}

  bool CanDebug(TargetSP, bool) override { return true; }
  Status DoDestroy() override { return {}; }
  void RefreshStateAfterStop() override {}
  bool IsAlive() override { return true; }
  bool DoUpdateThreadList(ThreadList &, ThreadList &) override { return false; }
  llvm::StringRef GetPluginName() override { return "fake"; }

  size_t DoReadMemory(const ProcessAddress &process_addr, void *buf,
                      size_t size, Status &error) override {
    const addr_t vm_addr = process_addr.GetValue();
    if (vm_addr < g_base_addr || vm_addr >= g_base_addr + m_memory.size()) {
      error = Status::FromErrorString("address is not mapped");
      return 0;
    }
    const size_t offset = vm_addr - g_base_addr;
    const size_t bytes = std::min(size, m_memory.size() - offset);
    std::memcpy(buf, m_memory.data() + offset, bytes);
    return bytes;
  }

  void SetMemory(const uint8_t *data, size_t size) {
    std::fill(m_memory.begin(), m_memory.end(), 0);
    std::memcpy(m_memory.data(), data, std::min(size, g_size));
    m_memory_cache.Flush(g_base_addr, g_size);
  }

private:
  std::vector<uint8_t> m_memory;
};

/// Exposes the readers the descriptor keeps for its own use.
class FuzzDescriptor : public GNUstepObjCClassDescriptor {
public:
  using GNUstepObjCClassDescriptor::GNUstepObjCClassDescriptor;
  using GNUstepObjCClassDescriptor::ReadIvarList;
  using GNUstepObjCClassDescriptor::ReadMethodList;
};

struct Model {
  const char *triple;
  DebuggerSP debugger_sp;
  TargetSP target_sp;
  ProcessSP process_sp;
};

// LP64, LLP64, ILP32 and big-endian ILP32, as in the unit tests. Never
// destroyed: a Debugger destroyed by a static destructor at exit calls into
// LLDB statics that are already gone (the no-op telemetry manager).
Model *const g_models = new Model[4]{{"x86_64-pc-linux", {}, {}, {}},
                                     {"x86_64-pc-windows-msvc", {}, {}, {}},
                                     {"i386-pc-linux", {}, {}, {}},
                                     {"powerpc-unknown-linux-gnu", {}, {}, {}}};

Model &GetModel(size_t index) {
  Model &model = g_models[index];
  if (model.process_sp)
    return model;
  ArchSpec arch(model.triple);
  PlatformSP platform_sp =
      arch.GetTriple().isOSWindows()
          ? PlatformWindows::CreateInstance(true, &arch)
          : platform_linux::PlatformLinux::CreateInstance(true, &arch);
  Platform::SetHostPlatform(platform_sp);
  model.debugger_sp = Debugger::CreateInstance();
  model.debugger_sp->GetTargetList().CreateTarget(
      *model.debugger_sp, "", arch, eLoadDependentsNo, platform_sp,
      model.target_sp);
  ListenerSP listener_sp(Listener::MakeListener("fake"));
  model.process_sp =
      std::make_shared<FakeProcess>(model.target_sp, listener_sp);
  struct TargetHack : public Target {
    void SetProcess(ProcessSP process) { m_process_sp = process; }
  };
  static_cast<TargetHack *>(model.target_sp.get())
      ->SetProcess(model.process_sp);
  return model;
}

void Exercise(ObjCLanguageRuntime::ClassDescriptor &descriptor) {
  if (!descriptor.IsValid())
    return;
  (void)descriptor.GetClassName();
  (void)descriptor.GetInstanceSize();
  (void)descriptor.IsKVO();
  const size_t num_ivars = descriptor.GetNumIVars();
  for (size_t i = 0; i < num_ivars; ++i) {
    auto ivar = descriptor.GetIVarAtIndex(i);
    (void)ivar.m_name;
  }
  descriptor.Describe(
      [](ObjCLanguageRuntime::ObjCISA) {},
      [](const char *name, const char *types) { return false; },
      [](const char *name, const char *types) { return false; },
      [](const char *name, const char *type, addr_t offset_ptr,
         uint64_t size) { return false; });
}
} // namespace

extern "C" int LLVMFuzzerInitialize(int *argc, char ***argv) {
  FileSystem::Initialize();
  HostInfo::Initialize();
  platform_linux::PlatformLinux::Initialize();
  PlatformWindows::Initialize();
  return 0;
}

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size < 3)
    return 0;
  Model &model = GetModel(data[0] & 0x3);
  auto &process = *static_cast<FakeProcess *>(model.process_sp.get());
  process.SetMemory(data + 3, size - 3);

  addr_t offset = (data[1] | (data[2] << 8)) % g_size;
  if (!(data[0] & 0x80))
    offset &= ~static_cast<addr_t>(process.GetAddressByteSize() - 1);

  FuzzDescriptor descriptor(model.process_sp, g_base_addr + offset);
  (void)descriptor.ReadMethodList();
  uint64_t instance_size = 0;
  (void)descriptor.ReadIvarList(&instance_size);
  Exercise(descriptor);
  if (auto metaclass = descriptor.GetMetaclass())
    Exercise(*metaclass);

  // Callers walk the superclass chain; walk it the same way, but stop where
  // a caller would (the plugin itself bounds what it reads per class).
  auto superclass = descriptor.GetSuperclass();
  for (int depth = 0; superclass && depth < 64; ++depth) {
    Exercise(*superclass);
    superclass = superclass->GetSuperclass();
  }
  return 0;
}
