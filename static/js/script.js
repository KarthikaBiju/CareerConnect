// Small progressive enhancement: prevent accidental duplicate submits.
document.querySelectorAll("form").forEach((form) => {
  form.addEventListener("submit", () => {
    const submitButton = form.querySelector('button[type="submit"], button:not([type])');
    if (submitButton && form.checkValidity()) {
      submitButton.dataset.originalText = submitButton.textContent;
      submitButton.disabled = true;
      submitButton.textContent = "Please wait…";
    }
  });
});
