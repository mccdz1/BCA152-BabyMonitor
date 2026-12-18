set(sdk edge-impulse-sdk)
set(port ${sdk}/porting/espressif)
file(GLOB_RECURSE sources
    tflite-model/*.cpp ${sdk}/classifier/*.cpp ${sdk}/dsp/*.cpp
    ${sdk}/tensorflow/*.cc ${sdk}/tensorflow/*.cpp ${sdk}/tensorflow/*.c
    ${sdk}/third_party/*.cpp ${sdk}/third_party/*.cc ${sdk}/third_party/*.c
    ${port}/*.cpp ${port}/*.c ${port}/*.S ${port}/*.s)
idf_component_register(SRCS detector.cpp ${sources}
    INCLUDE_DIRS "." ${sdk} ${sdk}/porting ${port}/ESP-NN ${port}/ESP-NN/include
        ${port}/esp-dsp/modules/common/include ${port}/esp-dsp/modules/fft/include
    REQUIRES esp_timer)
# Reserve the model workspace once so RainMaker traffic cannot fragment it between windows.
target_compile_definitions(${COMPONENT_LIB} PRIVATE EI_CLASSIFIER_ALLOCATION_STATIC=1)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wno-error)
target_compile_options(${COMPONENT_LIB} PRIVATE "$<$<COMPILE_LANGUAGE:C>:-include;${CMAKE_BINARY_DIR}/config/sdkconfig.h>")
