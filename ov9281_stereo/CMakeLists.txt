cmake_minimum_required(VERSION 3.8)
project(ov9281_stereo)

set(CMAKE_CXX_STANDARD 14)
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(libuvc REQUIRED)
find_package(OpenCV REQUIRED)
find_package(cv_bridge REQUIRED)

add_executable(publish
  src/publish.cpp
  src/publish_node.cpp
)
ament_target_dependencies(publish rclcpp std_msgs sensor_msgs libuvc OpenCV cv_bridge)
#target_link_libraries(publish libuvc.so ${OpenCV_LIBS})
target_link_libraries(publish libuvc.so)

add_executable(example
  src/example.c
)
ament_target_dependencies(example libuvc)
target_link_libraries(example libuvc.so)

install(
    TARGETS publish
    DESTINATION lib/${PROJECT_NAME}
)

ament_package()
