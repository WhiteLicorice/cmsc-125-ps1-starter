# CMSC 125 multilevel feedback queue examples.
#
#   make          build the simulator
#   make check    build the simulator, run every case, and compare its output
#   make clean    delete the simulator
#
# check runs each case, compares its output byte for byte with
# expected/<case>.txt, and repeats a failing case's diff. The comparison reads
# the files with cmp, so a missing or extra trailing newline fails.

CC      := cc
CFLAGS  := -std=c11 -Wall -Wextra -Werror
CASES   := learning gaming-old gaming-new boost-off boost-on

all: mlfq

mlfq: mlfq.c
	$(CC) $(CFLAGS) -o $@ $<

check: mlfq
	@pass=0; fail=0; \
	for case in $(CASES); do \
	  ./mlfq --case $$case > mlfq.tmp.out 2>&1; rc=$$?; \
	  if [ $$rc -ne 0 ]; then \
	    echo "$$case: FAIL (exit $$rc)"; fail=$$((fail + 1)); \
	  elif cmp -s expected/$$case.txt mlfq.tmp.out; then \
	    echo "$$case: ok"; \
	    pass=$$((pass + 1)); \
	  else \
	    echo "$$case: FAIL (output differs)"; \
	    diff -u expected/$$case.txt mlfq.tmp.out | head -20; \
	    fail=$$((fail + 1)); \
	  fi; \
	done; \
	rm -f mlfq.tmp.out; \
	echo "$$pass of $$((pass + fail)) outputs match"; \
	test $$fail -eq 0

clean:
	rm -f mlfq

.PHONY: all check clean
