import { computed, ref } from 'vue'

export function useBulkWorkflow(steps = ['Select / Import', 'Prepare & Validate', 'Review & Execute']) {
  const currentStep = ref(1)
  const totalSteps = steps.length

  const canGoBack = computed(() => currentStep.value > 1)
  const canGoNext = computed(() => currentStep.value < totalSteps)

  function goToStep(step) {
    if (step >= 1 && step <= totalSteps) {
      currentStep.value = step
    }
  }

  function nextStep() {
    if (canGoNext.value) currentStep.value += 1
  }

  function prevStep() {
    if (canGoBack.value) currentStep.value -= 1
  }

  return {
    steps,
    currentStep,
    canGoBack,
    canGoNext,
    goToStep,
    nextStep,
    prevStep,
  }
}

