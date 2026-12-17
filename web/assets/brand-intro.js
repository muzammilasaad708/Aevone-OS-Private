/* AEVONE OS brand intro: visual only, no authentication or routing changes. */
(() => {
  const key = 'aevone.brand.intro.v1';
  try { if (sessionStorage.getItem(key) === 'seen') return; sessionStorage.setItem(key, 'seen'); } catch (_) { /* storage unavailable */ }
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const overlay = document.createElement('div');
  overlay.className = 'aevone-intro';
  overlay.setAttribute('aria-label', 'AEVONE OS starting');
  overlay.setAttribute('role', 'status');
  overlay.innerHTML = '<div class="aevone-intro-inner"><img src="./assets/aevone-logo.svg" alt="" class="aevone-intro-logo" onerror="this.style.display=\'none\'"/><div class="aevone-intro-wordmark">AEVONE</div><div class="aevone-intro-sub">PERSONAL AGENCY WORKSPACE</div><div class="aevone-intro-sweep"></div></div>';
  document.body.appendChild(overlay);
  const dismiss = () => { overlay.classList.add('aevone-intro-out'); setTimeout(() => overlay.remove(), 260); };
  const timer = setTimeout(dismiss, reduced ? 150 : 2000);
  overlay.addEventListener('click', () => { clearTimeout(timer); dismiss(); }, { once: true });
})();
