(function () {
  'use strict';

  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  /* Sample tabs */
  const tabs = Array.from(document.querySelectorAll('.sample-tab'));
  const panels = Array.from(document.querySelectorAll('.sample-panel'));

  function loadPanel(panel) {
    const iframe = panel.querySelector('iframe[data-src]');
    if (iframe && !iframe.getAttribute('src')) {
      iframe.src = iframe.dataset.src;
    }
  }

  function activateCategory(category, options) {
    const opts = options || {};
    const targetTab = tabs.find(function (tab) { return tab.dataset.category === category; });
    if (!targetTab) return;

    tabs.forEach(function (tab) {
      const selected = tab === targetTab;
      tab.setAttribute('aria-selected', selected ? 'true' : 'false');
      tab.tabIndex = selected ? 0 : -1;
    });

    panels.forEach(function (panel) {
      const selected = panel.dataset.category === category;
      panel.hidden = !selected;
      if (selected) loadPanel(panel);
    });

    if (opts.focusTab) targetTab.focus();
    if (opts.scroll) {
      const section = document.getElementById('live-test');
      if (section) {
        section.scrollIntoView({
          behavior: reduceMotion.matches ? 'auto' : 'smooth',
          block: 'start'
        });
      }
    }
  }

  tabs.forEach(function (tab, index) {
    tab.addEventListener('click', function () {
      activateCategory(tab.dataset.category);
    });

    tab.addEventListener('keydown', function (event) {
      let nextIndex = -1;
      if (event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
      if (event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
      if (event.key === 'Home') nextIndex = 0;
      if (event.key === 'End') nextIndex = tabs.length - 1;
      if (nextIndex < 0) return;
      event.preventDefault();
      activateCategory(tabs[nextIndex].dataset.category, { focusTab: true });
    });
  });

  if (tabs.length > 0) {
    const initial = tabs.find(function (tab) { return tab.getAttribute('aria-selected') === 'true'; }) || tabs[0];
    activateCategory(initial.dataset.category);
  }

  document.querySelectorAll('.result-tile[data-category]').forEach(function (tile) {
    tile.addEventListener('click', function (event) {
      event.preventDefault();
      activateCategory(tile.dataset.category, { scroll: true });
    });
  });

  /* Section navigation */
  const navLinks = Array.from(document.querySelectorAll('.section-nav a[href^="#"]'));
  const navSections = navLinks.map(function (link) {
    const id = link.getAttribute('href').slice(1);
    return { link: link, section: document.getElementById(id) };
  }).filter(function (item) { return item.section; });
  let navFrame = null;

  function updateActiveNav() {
    const nav = document.querySelector('.section-nav');
    const offset = (nav ? nav.offsetHeight : 0) + 130;
    const marker = window.scrollY + offset;
    let current = null;

    navSections.forEach(function (item) {
      const top = item.section.getBoundingClientRect().top + window.scrollY;
      if (top <= marker) current = item;
    });

    navLinks.forEach(function (link) {
      if (current && link === current.link) {
        link.setAttribute('aria-current', 'location');
      } else {
        link.removeAttribute('aria-current');
      }
    });
  }

  function requestNavUpdate() {
    if (navFrame !== null) return;
    navFrame = window.requestAnimationFrame(function () {
      navFrame = null;
      updateActiveNav();
    });
  }

  window.addEventListener('scroll', requestNavUpdate, { passive: true });
  window.addEventListener('resize', requestNavUpdate);
  updateActiveNav();

  /* Gallery filters */
  const filterButtons = Array.from(document.querySelectorAll('.filter-button'));
  const shots = Array.from(document.querySelectorAll('.shot-card'));
  const galleryStatus = document.getElementById('gallery-status');

  function applyFilter(value) {
    let visible = 0;
    shots.forEach(function (card) {
      const show = value === 'all' || card.dataset.group === value;
      card.hidden = !show;
      if (show) visible += 1;
    });
    filterButtons.forEach(function (button) {
      const active = button.dataset.filter === value;
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    if (galleryStatus) {
      galleryStatus.textContent = '当前显示 ' + visible + ' 张截图。';
    }
  }

  filterButtons.forEach(function (button) {
    button.addEventListener('click', function () {
      applyFilter(button.dataset.filter);
    });
  });

  /* Lightbox */
  const dialog = document.getElementById('lightbox');
  const triggers = Array.from(document.querySelectorAll('.shot-open'));
  if (dialog && triggers.length > 0 && typeof dialog.showModal === 'function') {
    const titleEl = document.getElementById('lightbox-title');
    const imageEl = document.getElementById('lightbox-image');
    const captionEl = document.getElementById('lightbox-caption');
    const counterEl = document.getElementById('lightbox-counter');
    const closeButton = document.getElementById('lightbox-close');
    const previousButton = document.getElementById('lightbox-prev');
    const nextButton = document.getElementById('lightbox-next');
    let visibleTriggers = [];
    let currentIndex = 0;
    let opener = null;

    function renderLightbox() {
      const trigger = visibleTriggers[currentIndex];
      if (!trigger) return;
      const title = trigger.dataset.title || '截图预览';
      const caption = trigger.dataset.caption || '';
      titleEl.textContent = title;
      imageEl.src = trigger.dataset.full || trigger.getAttribute('href');
      imageEl.alt = '截图：' + title + '。' + caption;
      captionEl.textContent = caption;
      counterEl.textContent = (currentIndex + 1) + ' / ' + visibleTriggers.length;
    }

    function stepLightbox(direction) {
      if (visibleTriggers.length === 0) return;
      currentIndex = (currentIndex + direction + visibleTriggers.length) % visibleTriggers.length;
      renderLightbox();
    }

    function openLightbox(trigger) {
      visibleTriggers = triggers.filter(function (item) {
        const card = item.closest('.shot-card');
        return !card || !card.hidden;
      });
      currentIndex = visibleTriggers.indexOf(trigger);
      if (currentIndex < 0) {
        visibleTriggers = triggers;
        currentIndex = triggers.indexOf(trigger);
      }
      opener = trigger;
      renderLightbox();
      dialog.showModal();
      document.documentElement.classList.add('modal-open');
      closeButton.focus();
    }

    triggers.forEach(function (trigger) {
      trigger.addEventListener('click', function (event) {
        event.preventDefault();
        openLightbox(trigger);
      });
    });

    closeButton.addEventListener('click', function () {
      dialog.close();
    });

    previousButton.addEventListener('click', function () {
      stepLightbox(-1);
    });

    nextButton.addEventListener('click', function () {
      stepLightbox(1);
    });

    dialog.addEventListener('click', function (event) {
      if (event.target === dialog) dialog.close();
    });

    dialog.addEventListener('keydown', function (event) {
      if (event.key === 'ArrowLeft') {
        event.preventDefault();
        stepLightbox(-1);
      }
      if (event.key === 'ArrowRight') {
        event.preventDefault();
        stepLightbox(1);
      }
    });

    dialog.addEventListener('close', function () {
      document.documentElement.classList.remove('modal-open');
      if (opener) opener.focus();
    });
  }
})();
