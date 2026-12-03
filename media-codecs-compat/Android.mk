LOCAL_PATH := $(call my-dir)

ifeq ($(TARGET_DEVICE),degaswifi)
include $(CLEAR_VARS)
LOCAL_MODULE := degas_media_codecs
LOCAL_MODULE_CLASS := ETC
LOCAL_MODULE_STEM := media_codecs.xml
LOCAL_MODULE_TAGS := optional
LOCAL_PREBUILT_MODULE_FILE := $(call intermediates-dir-for,ETC,degas_media_codecs)/derived/media_codecs.xml

$(LOCAL_PREBUILT_MODULE_FILE): PRIVATE_NORMALIZER := $(LOCAL_PATH)/normalize_codecs.py
$(LOCAL_PREBUILT_MODULE_FILE): $(LOCAL_PATH)/../proprietary/system/etc/media_codecs.xml $(LOCAL_PATH)/normalize_codecs.py
	@echo "Normalize legacy codec declarations: $@"
	$(hide) python3 $(PRIVATE_NORMALIZER) $< $@

include $(BUILD_PREBUILT)
endif
