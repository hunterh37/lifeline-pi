// Feature flags. Each PlatformIO env sets these; the defaults below apply if one is missing.
//   HAS_IMU    1 = IMU fitted (BMI160 or MPU-6050)
//   HAS_SONAR  1 = HC-SR04 looking DOWN as a floor-zone sensor (room node, or on the bench next to the IMU)
//   HAS_SHOE   1 = shoe mode: HC-SR04 looking FORWARD from the toe for obstacles, IMU tracks gait
#pragma once

#ifndef HAS_IMU
#define HAS_IMU 1
#endif

#ifndef HAS_SONAR
#define HAS_SONAR 0
#endif

#ifndef HAS_SHOE
#define HAS_SHOE 0
#endif

#if HAS_SHOE && HAS_SONAR
#error "HAS_SHOE and HAS_SONAR both use the HC-SR04: pick one"
#endif
#if HAS_SHOE && !HAS_IMU
#error "Shoe mode needs the IMU (it gates the sonar to when the foot is flat)"
#endif

// Pendant fall detection looks for the torso going horizontal, which a foot can't show. A shoe uses its
// own fall monitor instead (lib/ShoeFall): walking interrupted, shoe tipped over and still.
#define FALL_DETECT (HAS_IMU && !HAS_SHOE)
#define USES_SONAR (HAS_SONAR || HAS_SHOE)

#if !defined(IMU_BMI160) && !defined(IMU_MPU6050)
#define IMU_BMI160
#endif
