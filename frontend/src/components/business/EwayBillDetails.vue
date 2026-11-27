<script setup>
import StatusBadge from '@/components/common/StatusBadge.vue'
import { formatDateTime } from '@/utils/formatters'

defineProps({
  record: { type: Object, default: null },
})
</script>

<template>
  <div v-if="record" class="ewb-details">
    <div class="detail-grid">
      <div><span class="dk">EWB Number</span><strong class="mono">{{ record.ewb_number }}</strong></div>
      <div><span class="dk">Status</span><StatusBadge :status="record.validity_status || record.status || 'active'" /></div>
      <div><span class="dk">Doc No</span><span>{{ record.doc_number || '-' }}</span></div>
      <div><span class="dk">Vehicle No</span><span class="mono">{{ record.vehicle_number || '-' }}</span></div>
      <div><span class="dk">Valid Until</span><span class="mono">{{ formatDateTime(record.valid_until) }}</span></div>
      <div><span class="dk">From PIN</span><span class="mono">{{ record.from_pincode || '-' }}</span></div>
      <div><span class="dk">To PIN</span><span class="mono">{{ record.to_pincode || '-' }}</span></div>
      <div><span class="dk">From Party</span><span>{{ record.from_gstin_info || '-' }}</span></div>
      <div><span class="dk">To Party</span><span>{{ record.to_gstin_info || '-' }}</span></div>
    </div>
  </div>
</template>

<style scoped>
.detail-grid {
  display: grid;
  gap: 0.65rem;
  font-size: 0.84rem;
}

.detail-grid > div {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  padding-bottom: 0.45rem;
  border-bottom: 1px solid var(--border-color);
}

.dk {
  color: var(--text-secondary);
  font-weight: 600;
  flex-shrink: 0;
}
</style>

