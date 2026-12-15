CXX = clang++
BASE = -std=c++20 -Wall -Wextra -Wpedantic
BINS = build/v0 build/v1 build/v2 build/v3 build/v4
.PHONY: all test profile levels
all: $(BINS)
levels: build/o1 build/o2
profile: build/profile1 build/profile2 build/profile3 build/profile4
build:
	mkdir -p build
build/v0: src/main.cpp | build
	$(CXX) $(BASE) -O0 -DSTAGE=1 $< -o $@
build/v%: src/main.cpp | build
	$(CXX) $(BASE) -O3 -DSTAGE=$* $< -o $@
build/o%: src/main.cpp | build
	$(CXX) $(BASE) -O$* -DSTAGE=1 $< -o $@
build/profile%: src/main.cpp | build
	$(CXX) $(BASE) -O3 -DSTAGE=$* -DPROFILE $< -o $@
test: all
	python3 tests/test.py
