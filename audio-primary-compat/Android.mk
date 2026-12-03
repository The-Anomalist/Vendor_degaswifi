LOCAL_PATH := $(call my-dir)

ifeq ($(TARGET_DEVICE),degaswifi)
include $(CLEAR_VARS)
LOCAL_MODULE := audio.primary.mrvl
LOCAL_MODULE_CLASS := SHARED_LIBRARIES
LOCAL_MODULE_SUFFIX := .so
LOCAL_MODULE_RELATIVE_PATH := hw
LOCAL_MODULE_TAGS := optional
LOCAL_STRIP_MODULE := false
LOCAL_PREBUILT_MODULE_FILE := $(call intermediates-dir-for,SHARED_LIBRARIES,audio.primary.mrvl)/derived/audio.primary.mrvl.so

$(LOCAL_PREBUILT_MODULE_FILE): PRIVATE_PATCHER := $(LOCAL_PATH)/patch_audio.py
$(LOCAL_PREBUILT_MODULE_FILE): $(LOCAL_PATH)/../proprietary/system/lib/hw/audio.primary.mrvl.so $(LOCAL_PATH)/patch_audio.py
	@echo "Derive read-only capability fix: $@"
	$(hide) python3 $(PRIVATE_PATCHER) $< $@

include $(BUILD_PREBUILT)
endif
