# Build and check the "Direct Execution, Traps, and Preemption" examples.
#
# These programs are user-level illustrations of kernel mechanisms. They show
# a trap, its cost, and a timer. They do not implement the kernel.

CC       ?= cc
CFLAGS   := -std=c11 -Wall -Wextra -Werror -D_POSIX_C_SOURCE=200809L
EXAMPLES := raw_syscall trap_cost timer_interrupt

.PHONY: all check clean

# Build every example.
all: $(EXAMPLES)

$(EXAMPLES): %: %.c
	$(CC) $(CFLAGS) -o $@ $<

# Build, run, and compare every example. Exit 0 only if all pass.
check: all
	@fail=0; count=0; \
	report() { count=$$((count + 1)); \
		if [ "$$1" = ok ]; then echo "PASS $$2"; else echo "FAIL $$2"; fail=$$((fail + 1)); fi; }; \
	./raw_syscall > raw.out 2>&1; rc=$$?; \
	printf 'limited direct execution\nlimited direct execution\nlibc write returned 25\nsyscall write returned 25\n' > raw.exp; \
	[ $$rc -eq 0 ] && cmp -s raw.exp raw.out && report ok raw_syscall || report bad raw_syscall; \
	out=$$(./trap_cost 2>&1); rc=$$?; \
	plain=$$(printf '%s\n' "$$out" | awk -F= '/^plain_call_ns=/{print $$2}'); \
	trap=$$(printf '%s\n' "$$out" | awk -F= '/^trap_call_ns=/{print $$2}'); \
	[ $$rc -eq 0 ] && awk -v p="$$plain" -v t="$$trap" 'BEGIN{exit !(t > p)}' && report ok trap_cost || report bad trap_cost; \
	out=$$(./timer_interrupt 2>&1); rc=$$?; \
	first=$$(printf '%s\n' "$$out" | sed -n '1p'); \
	deliveries=$$(printf '%s\n' "$$first" | sed -n 's/^timer fired \([0-9][0-9]*\) times$$/\1/p'); \
	iters=$$(printf '%s\n' "$$out" | sed -n 's/^loop iterations: //p'); \
	[ $$rc -eq 0 ] && [ -n "$$deliveries" ] && [ "$$deliveries" -ge 20 ] && [ -n "$$iters" ] && [ "$$iters" -gt 0 ] && report ok timer_interrupt || report bad timer_interrupt; \
	rm -f raw.out raw.exp; \
	echo "$$count examples, $$((count - fail)) passed, $$fail failed"; \
	[ $$fail -eq 0 ]

# Remove the built programs.
clean:
	rm -f $(EXAMPLES) raw.out raw.exp
