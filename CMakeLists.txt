cmake_minimum_required(VERSION 3.16)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(lab6_mic)
# PlatformIO compiles generated assembly without running Ninja's embed targets.
foreach(server mqtt claim_service ota)
    set(cert "rmaker_${server}_server.crt")
    execute_process(COMMAND "${CMAKE_COMMAND}"
        -D "DATA_FILE=${PROJECT_DIR}/managed_components/espressif__esp_rainmaker/server_certs/${cert}"
        -D "SOURCE_FILE=${CMAKE_BINARY_DIR}/${cert}.S" -D FILE_TYPE=TEXT
        -P "$ENV{IDF_PATH}/tools/cmake/scripts/data_file_embed_asm.cmake"
        COMMAND_ERROR_IS_FATAL ANY)
endforeach()
