# Near Far host tools. make test = unit tests; make bench = every number quoted in the docs (about 40 min on one core)
# make images = the closed loop with every eye picture ray traced (another 20 min)
CORE = ../firmware/components/nf_core
CXXFLAGS = -std=c++17 -O3 -march=native -Wall -Wextra -I$(CORE)/include -I$(CORE)/../nf_cam/include -I.
SRC = $(wildcard $(CORE)/src/*.cpp)
OUT = build
HDR = $(wildcard $(CORE)/include/*.h) $(wildcard *.h) $(CORE)/src/nf_prior.inc

RES = results

all: $(OUT)/track_bench $(OUT)/gaze_bench $(OUT)/scene $(OUT)/motion_bench $(OUT)/test
$(OUT)/%: %.cpp $(SRC) $(HDR)
	@mkdir -p $(OUT) $(RES)
	$(CXX) $(CXXFLAGS) $< $(SRC) -o $@
$(OUT)/test: $(CORE)/test/test_core.cpp $(SRC) $(HDR)
	@mkdir -p $(OUT)
	$(CXX) $(CXXFLAGS) $< $(SRC) -o $@
test: $(OUT)/test
	$(OUT)/test
# Rev B, the thin frame. Everything with NF_FRAME_REVB
revb: $(OUT)/gaze_bench_revb $(OUT)/two_state_revb
	$(OUT)/two_state_revb | tee $(RES)/two_state_revb.txt
	$(OUT)/gaze_bench_revb $(RES)/gaze_revb.csv | tee $(RES)/gaze_revb.txt
# two eye pictures for the web page
picture: $(OUT)/eye_picture_revb
	$(OUT)/eye_picture_revb $(OUT) | tee $(OUT)/eyes.txt
	python3 ../site/pictures.py
$(OUT)/%_revb: %.cpp $(SRC) $(HDR) $(CORE)/src/nf_prior_revb.inc
	@mkdir -p $(OUT) $(RES)
	$(CXX) $(CXXFLAGS) -DNF_FRAME_REVB $< $(SRC) -o $@
prior_revb:
	@mkdir -p $(OUT)
	$(CXX) $(CXXFLAGS) gen_prior.cpp -o $(OUT)/gen_prior && $(OUT)/gen_prior $(CORE)/src/nf_prior_revb.inc B
prior:
	@mkdir -p $(OUT)
	$(CXX) $(CXXFLAGS) gen_prior.cpp -o $(OUT)/gen_prior && $(OUT)/gen_prior $(CORE)/src/nf_prior.inc

# Each writes its table to results/*.txt and the raw numbers to results/*.csv
bench: track gaze scene motion cost
track: $(OUT)/track_bench
	NF_SEED=1000000 $(OUT)/track_bench 500 $(RES)/track.csv | tee $(RES)/track.txt
gaze: $(OUT)/gaze_bench
	$(OUT)/gaze_bench $(RES)/gaze.csv | tee $(RES)/gaze.txt
scene: $(OUT)/scene
	$(OUT)/scene --seeds 12 --minutes 4 --out $(RES) | tee $(RES)/scene.txt
images: $(OUT)/scene
	$(OUT)/scene --images --seeds 2 --minutes 1 --out $(RES) | tee $(RES)/scene_images.txt
motion: $(OUT)/motion_bench
	$(OUT)/motion_bench $(RES)/motion.csv | tee $(RES)/motion.txt
cost:
	sh cost.sh | tee $(RES)/cost.txt
	sh esp_size.sh | tee $(RES)/esp_size.txt
clean:
	rm -rf $(OUT)
.PHONY: all test revb prior_revb prior bench track gaze scene images motion cost clean
