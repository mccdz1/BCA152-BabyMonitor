#pragma once
#include <stdbool.h>
void cloud_init(void);
void cloud_sample(bool eligible, bool confirmed);
void cloud_loop(void);
