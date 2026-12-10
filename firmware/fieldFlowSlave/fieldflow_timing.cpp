#include "fieldflow_timing.h"

namespace
{
    constexpr uint32_t REPORT_INTERVAL_MS = 1000;
    constexpr uint32_t POC_CYCLE_TARGET_US = 5000;

    uint32_t loopStartUs = 0;
    uint32_t schedulerStartUs = 0;
    uint32_t reportStartMs = 0;
    uint64_t loopSumUs = 0;
    uint32_t loopSamples = 0;

    FieldFlowTimingSnapshot stats = {};
}

void fieldflowTimingBegin()
{
    const uint32_t now = micros();
    stats.loopMinUs = UINT32_MAX;
    stats.loopMaxUs = 0;
    stats.schedulerMaxUs = 0;
    stats.driverMaxUs = 0;
    stats.etlMaxUs = 0;
    stats.deadlineMissCount = 0;
    loopSumUs = 0;
    loopSamples = 0;
    reportStartMs = millis();
    loopStartUs = now;
}

void fieldflowTimingLoopBegin()
{
    loopStartUs = micros();
}

void fieldflowTimingLoopEnd()
{
    const uint32_t elapsed = micros() - loopStartUs;
    stats.loopLastUs = elapsed;
    if (elapsed > stats.loopMaxUs) stats.loopMaxUs = elapsed;
    if (elapsed < stats.loopMinUs) stats.loopMinUs = elapsed;
    loopSumUs += elapsed;
    loopSamples++;
    stats.loopCount++;

    // Ini mengukur durasi loop utama, bukan periode start-to-start.
    // Deadline miss di sini hanya indikator loop body > target 5 ms.
    if (elapsed > POC_CYCLE_TARGET_US)
        stats.deadlineMissCount++;
}

void fieldflowTimingSchedulerBegin()
{
    schedulerStartUs = micros();
}

void fieldflowTimingSchedulerEnd()
{
    const uint32_t elapsed = micros() - schedulerStartUs;
    stats.schedulerLastUs = elapsed;
    if (elapsed > stats.schedulerMaxUs) stats.schedulerMaxUs = elapsed;
}

void fieldflowTimingDriverRecord(uint32_t elapsedUs)
{
    stats.driverLastUs = elapsedUs;
    if (elapsedUs > stats.driverMaxUs) stats.driverMaxUs = elapsedUs;
}

void fieldflowTimingETLRecord(uint32_t elapsedUs)
{
    stats.etlLastUs = elapsedUs;
    if (elapsedUs > stats.etlMaxUs) stats.etlMaxUs = elapsedUs;
}

FieldFlowTimingSnapshot fieldflowTimingGetSnapshot()
{
    FieldFlowTimingSnapshot copy = stats;
    copy.loopAvgUs = loopSamples ? (uint32_t)(loopSumUs / loopSamples) : 0;
    return copy;
}

void fieldflowTimingReportLoop()
{
    const uint32_t now = millis();
    if ((uint32_t)(now - reportStartMs) < REPORT_INTERVAL_MS)
        return;
    reportStartMs = now;

    const FieldFlowTimingSnapshot s = fieldflowTimingGetSnapshot();
    Serial.println();
    Serial.println("========== FIELD FLOW TIMING BASELINE ==========");
    Serial.printf("Main loop   last/avg/max : %lu / %lu / %lu us\n",
                  (unsigned long)s.loopLastUs,
                  (unsigned long)s.loopAvgUs,
                  (unsigned long)s.loopMaxUs);
    Serial.printf("Scheduler   last/max     : %lu / %lu us\n",
                  (unsigned long)s.schedulerLastUs,
                  (unsigned long)s.schedulerMaxUs);
    Serial.printf("Driver read last/max     : %lu / %lu us\n",
                  (unsigned long)s.driverLastUs,
                  (unsigned long)s.driverMaxUs);
    Serial.printf("ETL publish last/max     : %lu / %lu us\n",
                  (unsigned long)s.etlLastUs,
                  (unsigned long)s.etlMaxUs);
    Serial.printf("Loop count               : %lu\n", (unsigned long)s.loopCount);
    Serial.printf("Loop body > 5000 us      : %lu\n", (unsigned long)s.deadlineMissCount);
    Serial.println("NOTE: loop body duration is not start-to-start cycle jitter.");
    Serial.println("=================================================");

    // Reset windowed counters while retaining lifetime maxima/last values.
    loopSumUs = 0;
    loopSamples = 0;
    stats.loopCount = 0;
    stats.deadlineMissCount = 0;
    stats.loopMinUs = UINT32_MAX;
    stats.loopMaxUs = 0;
    stats.schedulerMaxUs = 0;
    stats.driverMaxUs = 0;
    stats.etlMaxUs = 0;
}
