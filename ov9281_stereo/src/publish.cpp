#include <libuvc/libuvc.h>
#include <stdio.h>
#include <string.h>
#include <signal.h>
#include "publish_node.hpp"

uvc_device* find_device(uvc_context* ctx) {
    uvc_device **list;
    if (uvc_get_device_list(ctx, &list) != UVC_SUCCESS) return NULL;

    uvc_device *dev = NULL; uvc_device_descriptor *desc;
    for (int i=0, f=0; !f && list[i]; ++i) if (uvc_get_device_descriptor(list[i], &desc) == UVC_SUCCESS) {
        if (strcasecmp(desc->product, "TSTC Web Camera") == 0) {
            uvc_ref_device(dev = list[i]);
            f = 1;
        }
        uvc_free_device_descriptor(desc);
    }

    uvc_free_device_list(list, 1);
    return dev;
}

bool find_format(uvc_device_handle *devh, uvc_vs_desc_subtype frame_format, int width, int height, int fps) {
    for (const uvc_format_desc *fmt_desc = uvc_get_format_descs(devh); fmt_desc; fmt_desc = fmt_desc -> next)
        if (fmt_desc -> bDescriptorSubtype == frame_format)
            for (const uvc_frame_desc *frm_desc = fmt_desc -> frame_descs; frm_desc; frm_desc = frm_desc -> next)
                if (frm_desc -> wWidth == width && frm_desc -> wHeight == height && 
                    int(10000000. / frm_desc -> dwDefaultFrameInterval + .5) == fps) return true;
    return false;
}

void callback(uvc_frame *frame, void *ptr) {
    (*(std::shared_ptr<PublishNode> *)ptr) -> publish(frame->capture_time_finished.tv_sec, 
        frame->capture_time_finished.tv_nsec, (u_char *)frame->data, frame->data_bytes);
}

void terminate(int sig) {
    rclcpp::shutdown();
}

int main(int argc, char **argv) {
    uvc_context *ctx;
    uvc_error res = uvc_init(&ctx, NULL);
    if (res < 0) {
        uvc_perror(res, "uvc_init");
        return res;
    }
    puts("UVC initialized");

    uvc_device *dev = find_device(ctx);
    if (dev != NULL) {
        uvc_device_handle *devh;
        uvc_error res = uvc_open(dev, &devh);
        if (res == UVC_SUCCESS) {
            puts("Device opened");

            if (find_format(devh, UVC_VS_FORMAT_MJPEG, 2560, 800, 60)) {
                puts("format: MJPG 2560x800 60fps");

                uvc_stream_ctrl_t ctrl;
                res = uvc_get_stream_ctrl_format_size(devh, &ctrl, UVC_FRAME_FORMAT_MJPEG, 2560, 800, 60);
                if (res == UVC_SUCCESS) {
                    uvc_print_stream_ctrl(&ctrl, stderr);

                    rclcpp::init(argc, argv);
                    std::shared_ptr<PublishNode> n = std::make_shared<PublishNode>();
                    res = uvc_start_streaming(devh, &ctrl, callback, (void *) &n, 0);
                    if (res == UVC_SUCCESS) {
                        puts("Streaming...");

                        puts("Enabling auto exposure ...");
                        const uint8_t UVC_AUTO_EXPOSURE_MODE_AUTO = 2;
                        res = uvc_set_ae_mode(devh, UVC_AUTO_EXPOSURE_MODE_AUTO);
                        if (res == UVC_ERROR_PIPE) {
                            puts(" ... full AE not supported, trying aperture priority mode");
                            const uint8_t UVC_AUTO_EXPOSURE_MODE_APERTURE_PRIORITY = 8;
                            res = uvc_set_ae_mode(devh, UVC_AUTO_EXPOSURE_MODE_APERTURE_PRIORITY);
                            if (res < 0) uvc_perror(res, " ... uvc_set_ae_mode failed to enable aperture priority mode");
                            else puts(" ... enabled aperture priority auto exposure mode");
                        } else if (res == UVC_SUCCESS) puts(" ... enabled auto exposure");
                        else uvc_perror(res, " ... uvc_set_ae_mode failed to enable auto exposure mode");

                        signal(SIGINT, terminate);
                        signal(SIGTSTP, terminate);
                        signal(SIGQUIT, terminate);
                        signal(SIGTERM, terminate);
                        rclcpp::spin(n);

                        uvc_stop_streaming(devh);
                        puts("Done streaming.");
                    } else uvc_perror(res, "start_streaming"); 
                } else uvc_perror(res, "get_mode");
            } else {
                printf("unsupported format: MJPG 2560x800 60fps, available formats:\n");
                uvc_print_diag(devh, stderr);
            }

            uvc_close(devh);
            puts("Device closed");
        } else uvc_perror(res, "uvc_open");

        uvc_unref_device(dev);
    } else uvc_perror(UVC_ERROR_NO_DEVICE, "uvc_find_device");

    uvc_exit(ctx);
    puts("UVC exited");

    return 0;
}