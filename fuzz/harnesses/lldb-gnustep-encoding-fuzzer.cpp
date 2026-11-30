//===-- lldb-gnustep-encoding-fuzzer.cpp ----------------------------------===//
//
// Part of the LLVM Project, under the Apache License v2.0 with LLVM Exceptions.
// See https://llvm.org/LICENSE.txt for license information.
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
//
//===----------------------------------------------------------------------===//
//
// Fuzzes GNUstepObjCTypeEncodingParser::RealizeType, which turns type
// encodings read from the inferior (ivar and method types) into clang types.
//
// Input: byte 0 picks the data model (low 3 bits) and for_expression (bit 7);
// the rest is the encoding.
//
//===----------------------------------------------------------------------===//

#include "Plugins/LanguageRuntime/ObjC/GNUstepObjCRuntime/GNUstepObjCTypeEncodingParser.h"
#include "Plugins/ExpressionParser/Clang/ClangUtil.h"
#include "Plugins/TypeSystem/Clang/TypeSystemClang.h"
#include "lldb/Host/FileSystem.h"
#include "lldb/Host/HostInfo.h"
#include "lldb/Symbol/CompilerType.h"

#include <memory>
#include <string>

using namespace lldb_private;

namespace {
constexpr const char *g_triples[] = {
    "x86_64-pc-linux",           // LP64
    "x86_64-pc-windows-msvc",    // LLP64
    "i386-pc-linux",             // ILP32
    "aarch64-unknown-linux-gnu", // unsigned plain char
    "powerpc-unknown-linux-gnu", // big-endian ILP32
};
constexpr size_t g_num_models = sizeof(g_triples) / sizeof(g_triples[0]);

struct Model {
  llvm::Triple triple;
  std::shared_ptr<TypeSystemClang> ast_sp;
  std::unique_ptr<GNUstepObjCTypeEncodingParser> parser;
  unsigned uses = 0;
};
// Never destroyed, so that no AST outlives LLDB's statics at exit.
Model *const g_models = new Model[g_num_models];

// Every realized type lives in the AST, so start a fresh one now and then to
// keep memory bounded across a long run.
constexpr unsigned g_uses_per_ast = 1000;

Model &GetModel(size_t index) {
  Model &model = g_models[index];
  if (!model.ast_sp || model.uses++ >= g_uses_per_ast) {
    model.parser.reset();
    model.triple = llvm::Triple(g_triples[index]);
    model.ast_sp =
        std::make_shared<TypeSystemClang>("fuzz ASTContext", model.triple);
    model.parser = std::make_unique<GNUstepObjCTypeEncodingParser>(model.triple);
    model.uses = 0;
  }
  return model;
}
} // namespace

extern "C" int LLVMFuzzerInitialize(int *argc, char ***argv) {
  FileSystem::Initialize();
  HostInfo::Initialize();
  return 0;
}

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size < 1)
    return 0;
  Model &model = GetModel((data[0] & 0x7) % g_num_models);
  const bool for_expression = data[0] & 0x80;
  // RealizeType takes a C string, as the runtime hands it one.
  const std::string encoding(reinterpret_cast<const char *>(data + 1),
                             size - 1);

  CompilerType type = model.parser->RealizeType(
      *model.ast_sp, encoding.c_str(), for_expression);
  if (type) {
    // Lay the type out, as printing a value of it would. For expressions,
    // `?` realizes to clang's UnknownAny placeholder, as in Apple's parser:
    // it only goes into method declarations for Sema, which makes the user
    // cast it, and clang can't lay it out. Nothing in LLDB tries to.
    if (!ClangUtil::GetQualType(type)->isPlaceholderType()) {
      if (llvm::Expected<uint64_t> byte_size = type.GetByteSize(nullptr))
        (void)*byte_size;
      else
        llvm::consumeError(byte_size.takeError());
    }
    (void)type.GetTypeName();
    (void)type.GetNumFields();
  }
  return 0;
}
