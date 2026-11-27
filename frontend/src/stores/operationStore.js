import { defineStore } from 'pinia'
import { ref } from 'vue'
import { fetchSyncHistory, fetchAssignedSyncJobs } from '@/services/ewaybillService'
import { fetchExtensionHistory } from '@/services/extensionService'
import { fetchVehicleUpdateHistory } from '@/services/vehicleUpdateService'
import { fetchCewbGenerationHistory } from '@/services/consolidatedService'

export const useOperationStore = defineStore('operation', () => {
  const loading = ref(false)
  const error = ref(null)
  const items = ref([])

  async function loadAllOperations() {
    loading.value = true
    error.value = null
    try {
      const [syncLogs, assignedJobs, extHist, vehHist, cewbHist] = await Promise.allSettled([
        fetchSyncHistory(25),
        fetchAssignedSyncJobs(15),
        fetchExtensionHistory(50),
        fetchVehicleUpdateHistory(50),
        fetchCewbGenerationHistory(25),
      ])

      const unified = []

      if (syncLogs.status === 'fulfilled') {
        for (const s of syncLogs.value || []) {
          unified.push({
            id: `sync-${s.id}`,
            type: 'Expiring Sync',
            reference: `Sync #${s.id}`,
            status: s.status || 'completed',
            records_count: s.records_fetched ?? 0,
            detail: s.error_message || `Inserted ${s.records_inserted ?? 0}, Updated ${s.records_updated ?? 0}`,
            created_at: s.started_at || s.completed_at,
          })
        }
      }

      if (assignedJobs.status === 'fulfilled') {
        for (const a of assignedJobs.value || []) {
          unified.push({
            id: `assigned-${a.id}`,
            type: 'Assigned Sync',
            reference: `Job #${a.id}`,
            status: a.status || 'completed',
            records_count: a.total_records_fetched ?? 0,
            detail: `${a.completed_batches ?? 0}/${a.total_batches ?? 0} batches`,
            created_at: a.started_at || a.completed_at,
          })
        }
      }

      if (extHist.status === 'fulfilled') {
        for (const e of extHist.value || []) {
          unified.push({
            id: `ext-${e.id}`,
            type: 'EWB Extension',
            reference: e.ewb_number,
            status: e.execution_status || 'pending',
            records_count: 1,
            detail: e.portal_response || e.remarks || '-',
            created_at: e.verified_at || e.created_at,
          })
        }
      }

      if (vehHist.status === 'fulfilled') {
        for (const v of vehHist.value || []) {
          unified.push({
            id: `veh-${v.id}`,
            type: 'Part-B Update',
            reference: v.ewb_number,
            status: v.execution_status || 'pending',
            records_count: 1,
            detail: v.portal_response || v.requested_vehicle || '-',
            created_at: v.verified_at || v.created_at,
          })
        }
      }

      if (cewbHist.status === 'fulfilled') {
        for (const c of cewbHist.value || []) {
          unified.push({
            id: `cewb-${c.id}`,
            type: 'CEWB Generation',
            reference: c.generated_cewb_number || `Group #${c.id}`,
            status: c.execution_status || 'pending',
            records_count: c.ewb_count ?? 1,
            detail: c.portal_response || c.vehicle_number || '-',
            created_at: c.created_at,
          })
        }
      }

      unified.sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')))
      items.value = unified
    } catch (err) {
      error.value = err.message
    } finally {
      loading.value = false
    }
  }

  return {
    loading,
    error,
    items,
    loadAllOperations,
  }
})

