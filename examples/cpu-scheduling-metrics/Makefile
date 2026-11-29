# Build and check the "CPU Scheduling and Multilevel Feedback Queues" simulator.
#
# schedsim.c holds the model and the printer. demo_cases.c holds the cases this
# program runs. Each case prints one schedule and its metrics. make check
# compares the output of every case with the recorded output in expected/.

CC       ?= cc
CFLAGS   := -std=c11 -Wall -Wextra -Werror
BIN      := schedsim
SOURCES  := schedsim.c demo_cases.c

CASES := fifo-basic fifo-convoy sjf-convoy fifo-arrivals sjf-arrivals \
         stcf-arrivals stcf-same

.PHONY: all check clean

# Build the simulator.
all: $(BIN)

$(BIN): $(SOURCES) schedsim.h
	$(CC) $(CFLAGS) -o $@ $(SOURCES)

# Run every case and compare it with its expected output.
# A case fails when the program exits nonzero, even if its output matches.
# Exit 0 only when every case passes.
check: all
	@fail=0; count=0; \
	for c in $(CASES); do \
		count=$$((count + 1)); \
		./$(BIN) $$c > case.out 2>&1; rc=$$?; \
		if [ $$rc -ne 0 ]; then \
			echo "FAIL $$c (exit $$rc)"; fail=$$((fail + 1)); \
		elif diff -u expected/$$c.txt case.out >/dev/null; then \
			echo "PASS $$c"; \
		else \
			echo "FAIL $$c"; fail=$$((fail + 1)); \
			diff -u expected/$$c.txt case.out | head -20; \
		fi; \
	done; \
	rm -f case.out; \
	echo "$$count cases, $$((count - fail)) passed, $$fail failed"; \
	[ $$fail -eq 0 ]

# Remove the built program.
clean:
	rm -f $(BIN) case.out
