
#include "publish_node.hpp"
#include <vector>
#include <cv_bridge/cv_bridge.hpp>

PublishNode::ImageMsg::SharedPtr gen_image_msg(
    const cv::Mat& img, const std::string& frame_id, const PublishNode::Time& t, const std::string& encoding = "mono8") {
    cv_bridge::CvImage cv_image;
    cv_image.header.frame_id = frame_id;
    cv_image.header.stamp = t;
    cv_image.encoding = encoding;
    cv_image.image = img;
    return cv_image.toImageMsg();
}

PublishNode::PublishNode(): Node("publish") {
    // rclcpp::QoS qos = rclcpp::QoS(rclcpp::KeepLast(1))
    //                         .reliability(rclcpp::ReliabilityPolicy::BestEffort)
    //                         .durability(rclcpp::DurabilityPolicy::Volatile);
    // m_lpub = create_publisher<ImageMsg>("/camera/left", qos);
    // m_rpub = create_publisher<ImageMsg>("/camera/right", qos);
    m_lpub = create_publisher<ImageMsg>("/camera/left", 10);
    m_rpub = create_publisher<ImageMsg>("/camera/right", 10);
};

void PublishNode::publish(time_t ts_sec, long ts_nsec, const u_char *data, int bytes) {
    cv::Mat img = cv::imdecode(cv::Mat(std::vector<uchar>(data, data + bytes), false), cv::IMREAD_GRAYSCALE);
    int w = img.cols, h = img.rows, x = w / 2;
    if (w == 2560 || h == 800) {
        Time t;
        t.sec = ts_sec;
        t.nanosec = ts_nsec;
        cv::Mat rot;
        cv::rotate(img(cv::Rect(0, 0, x, h)), rot, cv::ROTATE_180);
        m_lpub->publish(*gen_image_msg(rot, "left_camera", t));
        cv::rotate(img(cv::Rect(x, 0, x, h)), rot, cv::ROTATE_180);
        m_rpub->publish(*gen_image_msg(rot, "right_camera", t));
        RCLCPP_INFO(get_logger(), "%ld.%09ld", ts_sec, ts_nsec);
    } else RCLCPP_ERROR(get_logger(), "jpeg data error");
}