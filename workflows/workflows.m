// Everyday debugging workflows on GNUstep: the things a developer does with a
// real app that the series' tests don't each cover. run_workflows.py drives
// LLDB through it; every stop is a named function, not a line number.
//
// Build (Linux, gnustep-base built against libobjc2):
//   clang -g -O0 -fobjc-runtime=gnustep-2.2 -fobjc-arc -fblocks \
//     -fobjc-exceptions -I<prefix>/include workflows.m -o workflows \
//     -L<prefix>/lib -Wl,-rpath,<prefix>/lib -lgnustep-base -lobjc
#import <Foundation/Foundation.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/prctl.h>
#endif

// Breakpoint targets, one per workflow.
void stop_in_observer(id observed, NSDictionary *change);

@protocol Greeter
- (NSString *)greet:(NSString *)name;
@end

@interface Account : NSObject <Greeter>
@property(nonatomic, copy) NSString *owner;
@property(nonatomic) NSInteger balance;
@property(nonatomic, strong) NSMutableArray *history;
- (instancetype)initWithOwner:(NSString *)owner;
- (void)deposit:(NSInteger)amount;
- (NSInteger)balanceAfter:(NSInteger)amount;
@end

@implementation Account
- (instancetype)initWithOwner:(NSString *)owner {
  if ((self = [super init])) {
    _owner = [owner copy];
    _history = [NSMutableArray array];
  }
  return self;
}
- (void)deposit:(NSInteger)amount {
  _balance += amount;
  [_history addObject:@(amount)];
}
- (NSInteger)balanceAfter:(NSInteger)amount {
  return _balance + amount;
}
- (NSString *)greet:(NSString *)name {
  return [NSString stringWithFormat:@"Hello %@, from %@", name, _owner];
}
- (NSString *)description {
  return [NSString stringWithFormat:@"<Account %@: %ld>", _owner, (long)_balance];
}
@end

@interface Account (Audit)
- (NSUInteger)transactionCount;
@end
@implementation Account (Audit)
- (NSUInteger)transactionCount {
  return [_history count];
}
@end

// A subclass the variables are not declared as, for dynamic types.
@interface SavingsAccount : Account
@property(nonatomic) double rate;
@end
@implementation SavingsAccount
@end

// Forwarding through a proxy, as distributed objects and mocks do.
@interface Forwarder : NSProxy {
  id _target;
}
- (instancetype)initWithTarget:(id)target;
@end
@implementation Forwarder
- (instancetype)initWithTarget:(id)target {
  _target = target;
  return self;
}
- (NSMethodSignature *)methodSignatureForSelector:(SEL)sel {
  return [_target methodSignatureForSelector:sel];
}
- (void)forwardInvocation:(NSInvocation *)invocation {
  [invocation invokeWithTarget:_target];
}
@end

// Key-value observing makes a hidden subclass of the observed object.
@interface Watcher : NSObject
@property(nonatomic) NSInteger changes;
@end
@implementation Watcher
- (void)observeValueForKeyPath:(NSString *)keyPath
                      ofObject:(id)object
                        change:(NSDictionary *)change
                       context:(void *)context {
  self.changes++;
  stop_in_observer(object, change);
}
@end

void stop_in_observer(id observed, NSDictionary *change) {
  (void)observed;
  (void)change;
}

__attribute__((noinline)) void stop_with_collections(Account *account, id savings, NSArray *array,
                           NSDictionary *dict, NSSet *set,
                           NSOrderedSet *ordered, NSAttributedString *attributed,
                           NSIndexSet *indexes, NSValue *range,
                           NSString *unicode, NSData *data, NSDate *date,
                           NSNumber *number, NSURL *url, SEL selector) {
  NSLog(@"array=%lu, dictionary=%lu", (unsigned long)array.count,
        (unsigned long)dict.count);
  (void)account; (void)savings; (void)set;
  (void)ordered; (void)attributed; (void)indexes; (void)range;
  (void)unicode; (void)data; (void)date; (void)number; (void)url;
  (void)selector;
}

__attribute__((noinline)) void stop_in_block(NSInteger captured, Account *account) {
  NSLog(@"block captured %ld for %@", (long)captured, account);
}

void stop_in_worker(NSString *label, Account *account) {
  (void)label;
  (void)account;
}

void stop_before_step(Account *account, id proxy) {
  (void)account;
  (void)proxy;
}

#if __has_feature(objc_arc_weak)
__attribute__((noinline)) void stop_with_weak_reference(
    Account *__weak *weakAccount, Account *loaded) {
  NSLog(@"%@ %@", *weakAccount, loaded);
}
#endif

__attribute__((noinline)) void stop_after_worker_catch(NSException *caught) {
  NSLog(@"%@", caught.reason);
}

void stop_after_catch(NSException *caught) {
  (void)caught;
}

void stop_with_big_collections(NSDictionary *big, NSArray *bigArray,
                               NSString *longString) {
  (void)big;
  (void)bigArray;
  (void)longString;
}

static int throw_on_worker;

@interface Worker : NSObject
@end
@implementation Worker
+ (void)work:(Account *)account {
  @autoreleasepool {
    NSString *label = [NSString stringWithFormat:@"worker-%d", 1];
    [account deposit:5];
    stop_in_worker(label, account);
    if (throw_on_worker) {
      @try {
        [NSException raise:@"WorkerException" format:@"raised on worker"];
      } @catch (NSException *caught) {
        stop_after_worker_catch(caught);
      }
    }
  }
}
@end

static void step_target(Account *account, id proxy) {
  stop_before_step(account, proxy);
  // `step` at each of these lines should land in the method it sends.
  NSInteger after = [account balanceAfter:10];
  NSString *greeting = [proxy greet:@"proxy"];
  NSUInteger count = [account transactionCount];
  NSLog(@"%ld %@ %lu", (long)after, greeting, (unsigned long)count);
}

int main(int argc, const char *argv[]) {
  @autoreleasepool {
    throw_on_worker = argc > 1 && strcmp(argv[1], "worker-exception") == 0;
    if (argc > 1 && strcmp(argv[1], "wait") == 0) {
      // For attaching: run until a debugger changes `waiting`.
      volatile int waiting = 1;
#ifdef PR_SET_PTRACER
      // Yama's ptrace_scope 1 only lets an ancestor attach; allow any.
      prctl(PR_SET_PTRACER, PR_SET_PTRACER_ANY, 0, 0, 0);
#endif
      Account *attached = [[SavingsAccount alloc] initWithOwner:@"attach"];
      fprintf(stderr, "pid %d waiting\n", getpid());
      while (waiting)
        usleep(100000);
      NSLog(@"%@", attached);
      return 0;
    }

    Account *account = [[Account alloc] initWithOwner:@"Ada"];
    [account deposit:100];
    [account deposit:-30];
    id savings = [[SavingsAccount alloc] initWithOwner:@"Grace"];
    [savings setRate:0.05];

    NSArray *array = @[ @1, @"two", account ];
    NSDictionary *dict = @{@"owner" : @"Ada", @"balance" : @70, @"nested" : @{@"k" : @"v"}};
    NSSet *set = [NSSet setWithObjects:@"a", @"b", nil];
    NSOrderedSet *ordered = [NSOrderedSet orderedSetWithObjects:@"x", @"y", @"z", nil];
    NSAttributedString *attributed =
        [[NSAttributedString alloc] initWithString:@"styled"];
    NSIndexSet *indexes = [NSIndexSet indexSetWithIndexesInRange:NSMakeRange(2, 5)];
    NSValue *range = [NSValue valueWithRange:NSMakeRange(3, 4)];
    NSString *unicode = @"naïve café ☕ 日本";
    NSData *data = [@"bytes" dataUsingEncoding:NSUTF8StringEncoding];
    NSDate *date = [NSDate dateWithTimeIntervalSince1970:0];
    NSNumber *number = @3.25;
    NSURL *url = [NSURL URLWithString:@"https://example.com/a?b=c"];
    stop_with_collections(account, savings, array, dict, set, ordered, attributed,
                          indexes, range, unicode, data, date, number, url,
                          @selector(deposit:));

#if __has_feature(objc_arc_weak)
    __weak Account *weakAccount = account;
    stop_with_weak_reference(&weakAccount, weakAccount);
#endif

    NSInteger captured = 42;
    void (^block)(NSInteger) = ^(NSInteger extra) {
      stop_in_block(captured + extra, account);
    };
    block(1);

    Watcher *watcher = [Watcher new];
    [account addObserver:watcher forKeyPath:@"balance" options:0 context:NULL];
    // Through the setter: KVO notifies on accessor calls, not ivar writes.
    account.balance = account.balance + 1;
    [account removeObserver:watcher forKeyPath:@"balance"];

    NSThread *thread = [[NSThread alloc] initWithTarget:[Worker class]
                                               selector:@selector(work:)
                                                 object:account];
    [thread start];
    while (![thread isFinished])
      usleep(1000);

    id proxy = [[Forwarder alloc] initWithTarget:account];
    step_target(account, proxy);

    @try {
      [array objectAtIndex:99];
    } @catch (NSException *e) {
      stop_after_catch(e);
    }

    NSMutableDictionary *big = [NSMutableDictionary dictionary];
    NSMutableArray *bigArray = [NSMutableArray array];
    for (int i = 0; i < 20000; i++) {
      [big setObject:@(i) forKey:[NSString stringWithFormat:@"key%d", i]];
      [bigArray addObject:@(i)];
    }
    NSMutableString *longString = [NSMutableString string];
    for (int i = 0; i < 5000; i++)
      [longString appendString:@"0123456789"];
    stop_with_big_collections(big, bigArray, longString);

    NSLog(@"%@ %@", account, [account greet:@"main"]);
  }
  return 0;
}
