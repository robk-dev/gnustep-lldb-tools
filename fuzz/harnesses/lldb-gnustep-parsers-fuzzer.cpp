//===-- lldb-gnustep-parsers-fuzzer.cpp -----------------------------------===//
//
// Part of the LLVM Project, under the Apache License v2.0 with LLVM Exceptions.
// See https://llvm.org/LICENSE.txt for license information.
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
//
//===----------------------------------------------------------------------===//
//
// Fuzzes the GNUstep plugin's small parsers and decoders of inferior data:
// - the method type splitter (method types read from the runtime);
// - __objc_ivar_offset_<class>.<ivar>.<type> symbol names;
// - tagged-pointer payloads (tiny strings, small ints, doubles and dates);
// - the date formatter, on whatever double those produce.
//
// Input: byte 0 picks the parser; the rest is its input.
//
//===----------------------------------------------------------------------===//

#include "Plugins/Language/ObjC/GNUstepFormatters.h"
#include "Plugins/LanguageRuntime/ObjC/GNUstepObjCRuntime/GNUstepObjCDeclVendor.h"
#include "Plugins/LanguageRuntime/ObjC/GNUstepObjCRuntime/GNUstepObjCRuntime.h"

#include "llvm/ADT/StringRef.h"

#include <cstring>
#include <string>

using namespace lldb_private;
using namespace lldb_private::formatters;

static void FormatDate(double seconds) {
  if (std::optional<std::string> date = GNUstepFormatDate(seconds))
    (void)date->size();
}

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size < 1)
    return 0;
  const uint8_t selector = data[0];
  const llvm::StringRef rest(reinterpret_cast<const char *>(data + 1),
                             size - 1);

  switch (selector % 4) {
  case 0: {
    // Method types are C strings in the inferior.
    const std::string types = rest.str();
    GNUstepObjCMethodTypeSplitter splitter(types.c_str());
    if (splitter.IsValid()) {
      (void)splitter.GetReturnType();
      for (size_t i = 0; i < splitter.GetNumArguments(); ++i)
        (void)splitter.GetArgumentType(i);
    }
    break;
  }
  case 1: {
    llvm::StringRef class_name, ivar_name;
    (void)GNUstepObjCRuntime::ParseIvarOffsetSymbol(rest, class_name,
                                                    ivar_name);
    break;
  }
  case 2: {
    // A tagged pointer: the next 8 bytes, on a 4- or 8-byte target.
    uint64_t ptr = 0;
    std::memcpy(&ptr, rest.data(), std::min<size_t>(rest.size(), 8));
    const uint32_t pointer_size = (selector & 0x80) ? 4 : 8;
    if (pointer_size == 4)
      ptr &= 0xffffffffULL;
    if (std::optional<std::string> s =
            GNUstepDecodeTinyString(ptr, pointer_size))
      (void)s->size();
    (void)GNUstepDecodeSmallInt(ptr, pointer_size);
    FormatDate(GNUstepDecodeSmallExtendedDouble(ptr));
    FormatDate(GNUstepDecodeSmallRepeatingDouble(ptr));
    FormatDate(GNUstepDecodeSmallDate(ptr));
    (void)GNUstepDecodeWideFlag(ptr & 0xff, lldb::eByteOrderLittle);
    (void)GNUstepDecodeWideFlag(ptr & 0xff, lldb::eByteOrderBig);
    break;
  }
  case 3: {
    // A date read straight from an NSDate's ivar, and a GSIMap bucket
    // layout read from debug info.
    double seconds = 0;
    std::memcpy(&seconds, rest.data(), std::min<size_t>(rest.size(), 8));
    FormatDate(seconds);
    uint64_t words[2] = {0, 0};
    if (rest.size() > 8)
      std::memcpy(words, rest.data() + 8,
                  std::min<size_t>(rest.size() - 8, sizeof(words)));
    (void)IsPlausibleGSIMapBucket(words[0], words[1],
                                  (selector & 0x80) ? 4 : 8);
    break;
  }
  }
  return 0;
}
