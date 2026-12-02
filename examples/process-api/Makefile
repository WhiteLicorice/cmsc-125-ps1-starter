# CMSC 125 "Processes and the Process API" examples.
#
#   make          build every example
#   make check    build every example, run it, and compare the output
#   make clean    delete the build output
#
# Every example is compiled with the same flags. The check compares output
# exactly when the program is deterministic, and by a stated property when it
# is not. It prints one line per example, then a line for the leftover-process
# check, then a count of the examples. It exits 0 only when every check passes.
#
# The buffering check needs `script`, because it runs that example once on a
# terminal and twice with the output redirected. Linux uses the util-linux
# form of `script`, and macOS uses the BSD form, so SCRIPT_CMD picks one.

CC     := cc
CFLAGS := -std=c11 -Wall -Wextra -Werror -D_POSIX_C_SOURCE=200809L
PROGS  := fork_basic fork_wait fork_copy fork_exec shell_loop buffering

ifeq ($(shell uname -s),Darwin)
SCRIPT_CMD := script -q /dev/null ./buffering
# The BSD form echoes the session's end-of-transmission as the printable pair
# ^D plus two backspaces, and the pty turns each newline into CR LF.
SCRIPT_STRIP := tr -d '\r\010\004' < script.out | sed 's/\^D//' > got.txt
else
SCRIPT_CMD := script -e -qc ./buffering /dev/null
SCRIPT_STRIP := tr -d '\r' < script.out > got.txt
endif

.PHONY: all check clean

all: $(PROGS)

$(PROGS): %: %.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f $(PROGS) raw.txt got.txt exp.txt out.txt unsorted.txt shell.in script.out

check: all
	@set -u; \
	pass=0; fail=0; bad=0; \
	ok() { printf 'PASS %s\n' "$$1"; pass=$$((pass + 1)); }; \
	no() { printf 'FAIL %s: %s\n' "$$1" "$$2"; fail=$$((fail + 1)); }; \
	report() { if [ "$$1" = 1 ]; then ok "$$2"; else no "$$2" "$$3"; fi; }; \
	\
	verdict=1; \
	./fork_basic > unsorted.txt 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	sort unsorted.txt > raw.txt; \
	sed 's/[0-9][0-9]*/N/g' raw.txt > got.txt; \
	printf 'child: pid N fork N\nparent: pid N fork N\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	awk '/^child:/{c=$$3; cf=$$5; nc++} \
	     /^parent:/{p=$$3; pf=$$5; np++} \
	     END{exit !((nc == 1) && (np == 1) && (cf == 0) && (pf == c) && (p != c))}' \
	    raw.txt || verdict=0; \
	report "$$verdict" fork_basic \
	  "the two lines or their return values do not match the fork contract"; \
	\
	verdict=1; \
	./fork_wait > raw.txt 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	sed 's/[0-9][0-9]*/N/g' raw.txt > got.txt; \
	printf 'child: pid N\nparent: pid N waited for N\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	awk '/^child:/{c=$$3} /^parent:/{w=$$6; p=$$3} \
	     END{exit !((w == c) && (p != c))}' raw.txt || verdict=0; \
	report "$$verdict" fork_wait \
	  "the child line is not first, or wait did not return the child pid"; \
	\
	verdict=1; \
	./fork_copy > got.txt 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	printf 'child: x = 400\nparent: x = 100\nparent: x = 300 after the change\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	report "$$verdict" fork_copy "the parent did not keep its own copy of x"; \
	\
	verdict=1; \
	./fork_exec > got.txt 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	printf 'the child is now echo\nparent: the child finished\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	report "$$verdict" fork_exec "the child did not run echo, or the parent did not wait"; \
	\
	verdict=1; \
	printf 'echo one\necho two\n' > shell.in; \
	./shell_loop < shell.in > got.txt 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	printf 'one\ntwo\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	report "$$verdict" shell_loop "the loop did not run both commands in order"; \
	\
	verdict=1; \
	./buffering > got.txt 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	printf 'before fork\nchild\nbefore fork\nparent\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	./buffering flush > got.txt 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	printf 'before fork\nchild\nparent\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	$(SCRIPT_CMD) > script.out 2>&1; rc=$$?; \
	[ $$rc -eq 0 ] || verdict=0; \
	$(SCRIPT_STRIP); \
	printf 'before fork\nchild\nparent\n' > exp.txt; \
	diff -u exp.txt got.txt > /dev/null || verdict=0; \
	report "$$verdict" buffering \
	  "the buffered copy of the line did not print twice with the output redirected"; \
	\
	leftover=$$(ps -e -o comm= | grep -c -E '^(fork_basic|fork_wait|fork_copy|fork_exec|shell_loop|buffering)$$' || true); \
	if [ "$$leftover" = 0 ]; then printf 'PASS %s\n' "no leftover process"; \
	else printf 'FAIL %s: %s still running\n' "no leftover process" "$$leftover"; bad=1; fi; \
	\
	rm -f raw.txt got.txt exp.txt unsorted.txt shell.in script.out; \
	printf '\n6 examples: %s passed, %s failed\n' "$$pass" "$$fail"; \
	test "$$fail" -eq 0 && test "$$bad" -eq 0
