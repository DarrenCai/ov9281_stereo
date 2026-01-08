#ifndef __PUBLISH_NODE_HPP__
#define __PUBLISH_NODE_HPP__

#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <builtin_interfaces/msg/time.hpp>
#include <opencv2/opencv.hpp>

class PublishNode : public rclcpp::Node
{
public:
    PublishNode();
    ~PublishNode() {};
    
    using ImageMsg = sensor_msgs::msg::Image;
    using Time = builtin_interfaces::msg::Time;

    void publish(time_t ts_sec, long ts_nsec, const u_char *data, int bytes);

private:
    rclcpp::Publisher<ImageMsg>::SharedPtr m_lpub, m_rpub;
};

#endif
