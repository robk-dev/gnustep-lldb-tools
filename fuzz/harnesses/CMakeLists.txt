# Local-only fuzzers for the GNUstep Objective-C runtime plugin and its
# formatters. Not for upstream unless a reviewer asks for them.
set(LLVM_LINK_COMPONENTS
  Support
  )

foreach(name encoding parsers class)
  add_llvm_fuzzer(lldb-gnustep-${name}-fuzzer
    EXCLUDE_FROM_ALL
    lldb-gnustep-${name}-fuzzer.cpp
    )
  if(TARGET lldb-gnustep-${name}-fuzzer)
    target_include_directories(lldb-gnustep-${name}-fuzzer PRIVATE ${LLDB_SOURCE_ROOT})
    target_link_libraries(lldb-gnustep-${name}-fuzzer
      PRIVATE
      lldbCore
      lldbHost
      lldbSymbol
      lldbTarget
      lldbUtility
      lldbPluginGNUstepObjCRuntime
      lldbPluginObjCLanguage
      lldbPluginExpressionParserClang
      lldbPluginTypeSystemClang
      lldbPluginPlatformLinux
      lldbPluginPlatformWindows
      )
  endif()
endforeach()
