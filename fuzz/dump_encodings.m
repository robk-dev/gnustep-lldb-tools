// Print every ivar and method type encoding gnustep-base's classes carry,
// one per line, prefixed "ivar " or "method ". Seeds for the encoding and
// method-type fuzzers.
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <stdio.h>
#include <stdlib.h>

static void dump_methods(Class cls) {
  unsigned int count = 0;
  Method *methods = class_copyMethodList(cls, &count);
  for (unsigned int i = 0; i < count; i++) {
    const char *types = method_getTypeEncoding(methods[i]);
    if (types)
      printf("method %s\n", types);
  }
  free(methods);
}

int main(void) {
  @autoreleasepool {
    [NSObject class];
    int count = objc_getClassList(NULL, 0);
    Class *classes = malloc(sizeof(Class) * count);
    count = objc_getClassList(classes, count);
    for (int i = 0; i < count; i++) {
      unsigned int n = 0;
      Ivar *ivars = class_copyIvarList(classes[i], &n);
      for (unsigned int j = 0; j < n; j++) {
        const char *types = ivar_getTypeEncoding(ivars[j]);
        if (types)
          printf("ivar %s\n", types);
      }
      free(ivars);
      dump_methods(classes[i]);
      dump_methods(object_getClass(classes[i]));
    }
    free(classes);
  }
  return 0;
}
