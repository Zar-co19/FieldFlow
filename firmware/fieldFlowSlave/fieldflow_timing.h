#ifndef FIELDFLOW_TIMING_H
#define FIELDFLOW_TIMING_H

#include <Arduino.h>

struct FieldFlowTimingSnapshot
{
    uint32_t loopLastUs;
    uint32_t loopMaxUs;
    uint32_t loopMinUs;
    uint32_t loopAvgUs;
    uint32_t schedulerLastUs;
    uint32_t schedulerMaxUs;
    uint32_t driverLastUs;
    uint32_t driverMaxUs;
    uint32_t etlLastUs;
    uint32_t etlMaxUs;
    uint32_t loopCount;
    uint32_t deadlineMissCount;
};

void fieldflowTimingBegin();
void fieldflowTimingLoopBegin();
void fieldflowTimingLoopEnd();
void fieldflowTimingSchedulerBegin();
void fieldflowTimingSchedulerEnd();
void fieldflowTimingDriverRecord(uint32_t elapsedUs);
void fieldflowTimingETLRecord(uint32_t elapsedUs);
void fieldflowTimingReportLoop();
FieldFlowTimingSnapshot fieldflowTimingGetSnapshot();

#endif
