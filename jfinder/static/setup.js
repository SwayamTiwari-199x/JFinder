document.addEventListener("DOMContentLoaded", () => {
  const serviceInput = document.getElementById("service-search");
  const modelInput = document.getElementById("model-search");
  const serviceSelect = document.querySelector('select[name="new_service"]');
  const modelSelect = document.querySelector('select[name="new_model"]');

  serviceInput?.addEventListener("input", () => {
    const query = serviceInput.value.trim().toLowerCase();
    for (const option of serviceSelect.options) {
      option.hidden = Boolean(query) && !option.text.toLowerCase().includes(query);
    }
    const selected = serviceSelect.selectedOptions[0];
    if (selected?.hidden) {
      const first = [...serviceSelect.options].find((option) => !option.hidden);
      if (first) serviceSelect.value = first.value;
    }
  });

  modelInput?.addEventListener("input", () => {
    const query = modelInput.value.trim().toLowerCase();
    for (const group of modelSelect.getElementsByTagName("optgroup")) {
      const groupMatches = group.label.toLowerCase().includes(query);
      let shown = 0;
      for (const option of group.options) {
        option.hidden = Boolean(query) && !groupMatches && !option.text.toLowerCase().includes(query);
        if (!option.hidden) shown += 1;
      }
      group.hidden = shown === 0;
    }
  });
});
