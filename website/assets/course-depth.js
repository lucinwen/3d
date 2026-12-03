'use strict';

for (const flow of document.querySelectorAll('[data-course-flow]')) {
  const steps = flow.querySelector('.depth-flow-steps');
  const buttons = [...steps.querySelectorAll('button')];
  const panels = buttons.map((button) => document.getElementById(button.getAttribute('aria-controls')));

  function selectStage(next) {
    buttons.forEach((button, index) => {
      button.setAttribute('aria-pressed', String(index === next));
      panels[index].hidden = index !== next;
    });
  }

  buttons.forEach((button, index) => button.addEventListener('click', () => selectStage(index)));
  function selectLinkedStage() {
    const linked = panels.findIndex((panel) => '#' + panel.id === location.hash);
    if (linked < 0) return false;
    selectStage(linked);
    panels[linked].scrollIntoView({block: 'nearest'});
    return true;
  }

  if (!selectLinkedStage()) selectStage(0);
  window.addEventListener('hashchange', selectLinkedStage);
  steps.hidden = false;
}
