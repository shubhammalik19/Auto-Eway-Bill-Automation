export const TRANSPORT_MODES = [
  { value: 'Road', label: 'Road' },
  { value: 'Rail', label: 'Rail' },
  { value: 'Air', label: 'Air' },
  { value: 'Ship', label: 'Ship' },
]

export const VEHICLE_TYPES = [
  { value: 'Regular', label: 'Regular' },
  { value: 'Over Dimensional Cargo', label: 'Over Dimensional Cargo' },
]

export const CONSIGNMENT_STATUSES = [
  { value: 'In Transit', label: 'In Transit' },
  { value: 'In Movement', label: 'In Movement' },
]

export const EXTENSION_REASONS = [
  { value: '1', label: '1 - Natural Calamity' },
  { value: '2', label: '2 - Law & Order' },
  { value: '4', label: '4 - Transhipment' },
  { value: '5', label: '5 - Accident' },
  { value: '99', label: '99 - Others' },
]

export const EXTENSION_REASON_LABELS = {
  1: 'Natural Calamity',
  2: 'Law & Order',
  4: 'Transhipment',
  5: 'Accident',
  99: 'Others',
}

export const VEHICLE_UPDATE_REASONS = [
  { value: '1', label: '1 - Due To Break Down' },
  { value: '2', label: '2 - Due To Transhipment' },
  { value: '3', label: '3 - Others' },
]

export const VEHICLE_UPDATE_REASON_LABELS = {
  1: 'Due To Break Down',
  2: 'Due To Transhipment',
  3: 'Others',
}

export const STATUS_SEVERITY_MAP = {
  active: 'success',
  completed: 'success',
  verified_success: 'success',
  eligible: 'success',
  ready: 'success',
  valid: 'success',
  expiring_today: 'warning',
  running: 'info',
  processing: 'info',
  pending: 'neutral',
  partial: 'warning',
  expired: 'error',
  failed: 'error',
  ineligible: 'error',
  incomplete: 'warning',
  uncertain: 'warning',
  cancelled: 'neutral',
}

export const INDIAN_STATES = [
  'ANDHRA PRADESH',
  'ARUNACHAL PRADESH',
  'ASSAM',
  'BIHAR',
  'CHHATTISGARH',
  'DELHI',
  'GOA',
  'GUJARAT',
  'HARYANA',
  'HIMACHAL PRADESH',
  'JAMMU AND KASHMIR',
  'JHARKHAND',
  'KARNATAKA',
  'KERALA',
  'MADHYA PRADESH',
  'MAHARASHTRA',
  'MANIPUR',
  'MEGHALAYA',
  'MIZORAM',
  'NAGALAND',
  'ODISHA',
  'PUNJAB',
  'RAJASTHAN',
  'SIKKIM',
  'TAMIL NADU',
  'TELANGANA',
  'TRIPURA',
  'UTTAR PRADESH',
  'UTTARAKHAND',
  'WEST BENGAL',
]

