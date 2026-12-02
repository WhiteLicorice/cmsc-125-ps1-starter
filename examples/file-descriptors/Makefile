# CMSC 125 "File Descriptors, Pipes, and Process Control" examples.
#
#   make          build every example
#   make check    build every example, run it, and compare its output
#   make clean    delete the binaries and the files the examples write
#
# check merges each example's standard output and standard error into a file,
# and compares the result byte for byte with expected/<name>.txt. Every example
# is deterministic, so every comparison is exact, and a missing or extra
# trailing newline fails. Every example ends on its own, so no timeout wraps a
# run. On macOS the check skips zombie, which reads /proc, and prints one line
# that names the skip. Every top process reaps the children it forks. In
# pipe_eof and orphan the middle child exits without reaping its grandchild.
#
# Every example sets stdout unbuffered, so the order you see is the order the
# writes ran.

CC       := cc
CFLAGS   := -std=c11 -Wall -Wextra -Werror -D_POSIX_C_SOURCE=200809L
EXAMPLES := fd_table redirect pipe_basic pipe_eof zombie orphan signal_kill
RUNTIME  := fd_table.txt redirect.out example.out

all: $(EXAMPLES)

$(EXAMPLES): %: %.c
	$(CC) $(CFLAGS) -o $@ $<

check: all
	@pass=0; fail=0; \
	for ex in $(EXAMPLES); do \
	  if [ "$$(uname -s)" = "Darwin" ] && [ "$$ex" = "zombie" ]; then \
	    echo "zombie: skipped on macOS (reads /proc, a Linux interface)"; \
	    continue; \
	  fi; \
	  ./$$ex > example.out 2>&1; rc=$$?; \
	  if [ $$rc -ne 0 ]; then \
	    echo "$$ex: FAIL (exit $$rc)"; \
	    fail=$$((fail + 1)); \
	    continue; \
	  fi; \
	  if cmp -s expected/$$ex.txt example.out; then \
	    echo "$$ex: ok"; \
	    pass=$$((pass + 1)); \
	  else \
	    echo "$$ex: FAIL (output differs)"; \
	    diff -u expected/$$ex.txt example.out | head -20; \
	    fail=$$((fail + 1)); \
	  fi; \
	done; \
	rm -f example.out; \
	echo "$$pass of $$((pass + fail)) outputs match"; \
	test $$fail -eq 0

clean:
	rm -f $(EXAMPLES) $(RUNTIME)

.PHONY: all check clean
