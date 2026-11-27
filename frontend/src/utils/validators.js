export function normalizeEwbNumber(value) {
  return String(value || '').replace(/\D/g, '')
}

export function isValidEwbNumber(value) {
  return /^\d{12}$/.test(normalizeEwbNumber(value))
}

export function normalizeVehicleNumber(value) {
  return String(value || '').replace(/[\s-]+/g, '').toUpperCase()
}

export function isValidVehicleNumber(value) {
  return /^[A-Z0-9]{4,15}$/.test(normalizeVehicleNumber(value))
}

export function normalizePincode(value) {
  return String(value || '').replace(/\D/g, '').slice(0, 6)
}

export function isValidPincode(value) {
  return /^[1-9]\d{5}$/.test(normalizePincode(value))
}

export function isValidDistanceKm(value) {
  const num = Number(value)
  return Number.isFinite(num) && num >= 1 && num <= 9999
}

export function inferStateFromPincode(pin) {
  const digits = String(pin || '').replace(/\D/g, '')
  if (digits.length < 2) return ''
  const p2 = Number(digits.slice(0, 2))
  const p3 = digits.length >= 3 ? Number(digits.slice(0, 3)) : 0
  if (p2 === 11) return 'DELHI'
  if (p2 === 12 || p2 === 13) return 'HARYANA'
  if (p2 >= 14 && p2 <= 16) return 'PUNJAB'
  if (p2 === 17) return 'HIMACHAL PRADESH'
  if (p2 === 18 || p2 === 19) return 'JAMMU AND KASHMIR'
  if (p2 >= 20 && p2 <= 28) return 'UTTAR PRADESH'
  if (p2 >= 30 && p2 <= 34) return 'RAJASTHAN'
  if (p2 >= 36 && p2 <= 39) return 'GUJARAT'
  if (p2 >= 40 && p2 <= 44) return 'MAHARASHTRA'
  if (p2 >= 45 && p2 <= 48) return 'MADHYA PRADESH'
  if (p2 === 49) return 'CHHATTISGARH'
  if (p2 === 50) return 'TELANGANA'
  if (p2 >= 51 && p2 <= 53) return 'ANDHRA PRADESH'
  if (p2 >= 56 && p2 <= 59) return 'KARNATAKA'
  if (p2 >= 60 && p2 <= 64) return 'TAMIL NADU'
  if (p2 >= 67 && p2 <= 69) return 'KERALA'
  if (p2 >= 70 && p2 <= 74) return 'WEST BENGAL'
  if (p2 >= 75 && p2 <= 77) return 'ODISHA'
  if (p2 === 78) return 'ASSAM'
  if (p2 === 79) {
    if (p3 >= 790 && p3 <= 792) return 'ARUNACHAL PRADESH'
    if (p3 === 793 || p3 === 794) return 'MEGHALAYA'
    if (p3 === 795) return 'MANIPUR'
    if (p3 === 796) return 'MIZORAM'
    if (p3 === 797 || p3 === 798) return 'NAGALAND'
    if (p3 === 799) return 'TRIPURA'
  }
  if (p2 >= 80 && p2 <= 82) return 'BIHAR'
  if (p2 >= 83 && p2 <= 85) return 'JHARKHAND'
  return ''
}

