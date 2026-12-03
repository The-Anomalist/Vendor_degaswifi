LOCAL_PATH := $(call my-dir)

ifeq ($(TARGET_DEVICE):$(TARGET_DEGAS_GALCORE_VERSION),degaswifi:5x)
include $(CLEAR_VARS)
LOCAL_MODULE := gralloc.mrvl
LOCAL_MODULE_CLASS := SHARED_LIBRARIES
LOCAL_MODULE_SUFFIX := .so
LOCAL_MODULE_RELATIVE_PATH := hw
LOCAL_MODULE_TAGS := optional
LOCAL_STRIP_MODULE := false
LOCAL_REQUIRED_MODULES := libdegas_fb_compat
LOCAL_PREBUILT_MODULE_FILE := $(call intermediates-dir-for,SHARED_LIBRARIES,gralloc.mrvl)/derived/gralloc.mrvl.so

$(LOCAL_PREBUILT_MODULE_FILE): PRIVATE_PATCHER := $(LOCAL_PATH)/patch_gralloc.py
$(LOCAL_PREBUILT_MODULE_FILE): $(LOCAL_PATH)/../proprietary/system/lib/hw/gralloc.mrvl.so $(LOCAL_PATH)/patch_gralloc.py
	@echo "Select explicit Degas Galcore5 framebuffer ABI: $@"
	$(hide) python3 $(PRIVATE_PATCHER) $< $@

include $(BUILD_PREBUILT)

include $(CLEAR_VARS)
LOCAL_MODULE := libdegas_fb_compat
LOCAL_SRC_FILES := fb_compat.c
LOCAL_SHARED_LIBRARIES := liblog
LOCAL_CFLAGS := -Wall -Wextra -Werror
LOCAL_MODULE_TAGS := optional
include $(BUILD_SHARED_LIBRARY)
endif
