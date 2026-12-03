'use strict';

for (const mesh of document.querySelectorAll('[data-intro-mesh]')) {
  const steps = mesh.querySelector('.intro-mesh-steps');
  const buttons = [...steps.querySelectorAll('button')];
  const caption = mesh.querySelector('.intro-mesh-caption');

  function selectStep(selected) {
    mesh.dataset.meshActive = selected.dataset.meshStep;
    caption.textContent = selected.dataset.meshCaption;
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button === selected));
    }
  }

  for (const button of buttons) {
    button.addEventListener('click', () => {
      mesh.dataset.meshInteracted = '';
      selectStep(button);
    });
  }
  selectStep(buttons[0]);
  steps.hidden = false;
}
