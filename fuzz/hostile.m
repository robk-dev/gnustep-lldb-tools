// An inferior whose Objective-C metadata and objects are corrupted, one case
// per variable, for running LLDB against under ASan and UBSan.
//
// `hostile valid` builds only well-formed objects; `hostile` also corrupts
// them. Both call stop_here() with every case live in main's frame. With
// HOSTILE_TRAP set, main then traps, for a core file for the core mutator.
//
// The layouts below are libobjc2's (objc/runtime.h, class.h, ivar.h,
// method.h) and gnustep-base's (GSString, GSArray, GSDictionary), for LP64.
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

struct gs_class {
  Class isa;
  Class super_class;
  const char *name;
  long version;
  unsigned long info;
  long instance_size;
  void *ivars;
  void *methods;
};

struct gs_method_list {
  struct gs_method_list *next;
  int count;
  size_t size;
};

struct gs_ivar_list {
  int count;
  size_t size;
};

static struct gs_class *raw(Class cls) { return (struct gs_class *)cls; }

static void method(id self, SEL _cmd) {}

static Class make_class(Class superclass, const char *name) {
  Class cls = objc_allocateClassPair(superclass, name, 0);
  class_addIvar(cls, "_value", sizeof(int), 2, "i");
  class_addIvar(cls, "_object", sizeof(id), 3, "@");
  class_addMethod(cls, @selector(poke), (IMP)method, "v16@0:8");
  objc_registerClassPair(cls);
  return cls;
}

static void set_ivar_word(id object, const char *ivar, size_t word,
                          uintptr_t value) {
  Ivar iv = class_getInstanceVariable(object_getClass(object), ivar);
  if (!iv) {
    fprintf(stderr, "no ivar %s in %s\n", ivar, object_getClassName(object));
    return;
  }
  char *base = (char *)object + ivar_getOffset(iv);
  memcpy(base + word * sizeof(uintptr_t), &value, sizeof(value));
}

static void set_ivar_u32(id object, const char *ivar, uint32_t value) {
  Ivar iv = class_getInstanceVariable(object_getClass(object), ivar);
  if (!iv) {
    fprintf(stderr, "no ivar %s in %s\n", ivar, object_getClassName(object));
    return;
  }
  memcpy((char *)object + ivar_getOffset(iv), &value, sizeof(value));
}

void stop_here(void) { asm volatile("" ::: "memory"); }

int main(int argc, char **argv) {
  @autoreleasepool {
    const int corrupt = argc < 2 || strcmp(argv[1], "valid") != 0;

    // Well-formed objects, so a valid run has something to show.
    NSString *string = [NSString stringWithFormat:@"%s-%d", "hostile", 42];
    NSString *wide = [NSString stringWithFormat:@"%C%C", 0x263a, 0x2603];
    NSArray *array = [NSArray arrayWithObjects:string, wide, @1, nil];
    NSDictionary *dict =
        [NSDictionary dictionaryWithObjectsAndKeys:string, @"a", wide, @"b",
                                                   array, @"c", nil];
    NSNumber *number = @3.25;
    NSDate *date = [NSDate dateWithTimeIntervalSinceReferenceDate:1e6];

    // Runtime-created classes: their metadata is on the heap, so writable.
    Class cyc_a = make_class([NSObject class], "CycA");
    Class cyc_b = make_class(cyc_a, "CycB");
    id cycle = class_createInstance(cyc_b, 0);

    Class deep_cls = [NSObject class];
    char name[32];
    for (int i = 0; i < 300; i++) {
      snprintf(name, sizeof(name), "Deep%03d", i);
      deep_cls = make_class(deep_cls, name);
    }
    id deep = class_createInstance(deep_cls, 0);

    Class ivars_cls = make_class([NSObject class], "HugeIvars");
    id huge_ivars = class_createInstance(ivars_cls, 0);
    Class neg_cls = make_class([NSObject class], "NegIvars");
    id neg_ivars = class_createInstance(neg_cls, 0);
    Class loop_cls = make_class([NSObject class], "LoopMethods");
    id loop_methods = class_createInstance(loop_cls, 0);
    Class name_cls = make_class([NSObject class], "BadName");
    id bad_name = class_createInstance(name_cls, 0);
    Class size_cls = make_class([NSObject class], "HugeSize");
    id huge_size = class_createInstance(size_cls, 0);

    NSString *huge_string = [NSString stringWithFormat:@"%s", "x"];
    NSString *huge_wide = [NSString stringWithFormat:@"%C", 0x263a];
    NSArray *huge_array = [NSArray arrayWithObjects:@1, @2, nil];
    NSDictionary *huge_map =
        [NSDictionary dictionaryWithObjectsAndKeys:@1, @"k", nil];

    uintptr_t self_isa_words[4] = {0};
    id self_isa = (id)self_isa_words;
    id unmapped = (id)(uintptr_t)0x1000;
    id tag7 = (id)(uintptr_t)0x4207;
    id tag5 = (id)(uintptr_t)0xfffffffffffffff5ULL;

    if (corrupt) {
      // A superclass chain that loops: CycA -> CycB -> CycA.
      raw(cyc_a)->super_class = cyc_b;
      raw(raw(cyc_a)->isa)->super_class = raw(cyc_b)->isa;

      // An ivar list claiming far more entries than it has.
      ((struct gs_ivar_list *)raw(ivars_cls)->ivars)->count = 0x7fffffff;
      ((struct gs_ivar_list *)raw(neg_cls)->ivars)->count = -1;

      // A method list whose `next` points back at itself.
      struct gs_method_list *methods = raw(loop_cls)->methods;
      if (methods)
        methods->next = methods;

      // A class name that runs into an unreadable page.
      long page = sysconf(_SC_PAGESIZE);
      char *pages = mmap(NULL, 2 * page, PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
      memset(pages, 'N', page);
      mprotect(pages + page, page, PROT_NONE);
      raw(name_cls)->name = pages + page - 16;

      // An instance size no compiler emits.
      raw(size_cls)->instance_size = 1L << 40;

      // String, array and map counts far beyond their storage.
      set_ivar_u32(huge_string, "_count", 0xffffffffu);
      set_ivar_u32(huge_wide, "_count", 0x80000010u);
      set_ivar_u32(huge_array, "_count", 0x7fffffffu);
      // GSIMapTable: zone, nodeCount, bucketCount, buckets, ...
      set_ivar_word(huge_map, "map", 2, (uintptr_t)1 << 40);

      // An object whose isa is itself.
      self_isa_words[0] = (uintptr_t)self_isa_words;
    }

    stop_here();
    // For a core file whose top frame is this one, with every case live.
    if (getenv("HOSTILE_TRAP"))
      __builtin_trap();
    printf("%p %p %p %p %p %p %p %p %p %p %p %p %p %p %p %p %p %p %p\n",
           string, wide, array, dict, number, date, cycle, deep, huge_ivars,
           neg_ivars, loop_methods, bad_name, huge_size, huge_string,
           huge_wide, huge_array, huge_map, self_isa, unmapped);
    printf("%p %p\n", tag7, tag5);
    if (corrupt)
      [self_isa description]; // A send to the corrupted receiver, to step into.
  }
  return 0;
}
