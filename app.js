document.addEventListener('DOMContentLoaded', () => {
  // 1. Mobile navigation drawer
  const drawer = document.getElementById('mobile-drawer');
  const openBtn = document.getElementById('drawer-open-btn');
  const closeBtn = document.getElementById('drawer-close-btn');

  if (drawer && openBtn) {
    openBtn.addEventListener('click', () => {
      drawer.showModal();
      openBtn.setAttribute('aria-expanded', 'true');
    });
  }
  if (drawer && closeBtn) {
    closeBtn.addEventListener('click', () => {
      drawer.close();
    });
  }
  if (drawer) {
    drawer.addEventListener('close', () => {
      if (openBtn) openBtn.setAttribute('aria-expanded', 'false');
    });
    drawer.addEventListener('click', (event) => {
      const rect = drawer.getBoundingClientRect();
      if (
        event.clientX < rect.left ||
        event.clientX > rect.right ||
        event.clientY < rect.top ||
        event.clientY > rect.bottom
      ) {
        drawer.close();
      }
    });
  }

  // 2. Accessible Password Visibility Toggles
  document.querySelectorAll('[data-toggle-pw]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const targetId = btn.getAttribute('data-toggle-pw');
      const input = document.getElementById(targetId);
      if (!input) return;
      const showing = input.type === 'text';
      input.type = showing ? 'password' : 'text';
      btn.setAttribute('aria-pressed', showing ? 'false' : 'true');
      btn.textContent = showing ? 'Show' : 'Hide';
    });
  });

  // 3. Accessible Tabbed Interfaces
  document.querySelectorAll('[data-tabs]').forEach((tabRoot) => {
    const tabs = Array.from(tabRoot.querySelectorAll('[role="tab"]'));
    const panels = Array.from(tabRoot.querySelectorAll('[role="tabpanel"]'));

    const activateTab = (targetTab, focusTab = false) => {
      tabs.forEach((tab) => {
        const isSelected = tab === targetTab;
        tab.setAttribute('aria-selected', isSelected ? 'true' : 'false');
        tab.setAttribute('tabindex', isSelected ? '0' : '-1');
      });
      panels.forEach((panel) => {
        const matches = panel.getAttribute('aria-labelledby') === targetTab.id;
        if (matches) {
          panel.removeAttribute('hidden');
          panel.setAttribute('tabindex', '0');
        } else {
          panel.setAttribute('hidden', 'until-found');
          panel.removeAttribute('tabindex');
        }
      });
      if (focusTab) targetTab.focus();
    };

    tabs.forEach((tab, idx) => {
      tab.addEventListener('click', () => activateTab(tab));
      tab.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight') {
          e.preventDefault();
          activateTab(tabs[(idx + 1) % tabs.length], true);
        } else if (e.key === 'ArrowLeft') {
          e.preventDefault();
          activateTab(tabs[(idx - 1 + tabs.length) % tabs.length], true);
        } else if (e.key === 'Home') {
          e.preventDefault();
          activateTab(tabs[0], true);
        } else if (e.key === 'End') {
          e.preventDefault();
          activateTab(tabs[tabs.length - 1], true);
        }
      });
    });

    panels.forEach((panel) => {
      panel.addEventListener('beforematch', () => {
        const tabId = panel.getAttribute('aria-labelledby');
        const tab = tabs.find((t) => t.id === tabId);
        if (tab) activateTab(tab);
      });
    });
  });

  // 4. Populate data-label on responsive tables automatically
  document.querySelectorAll('table.data-table').forEach((table) => {
    const headers = Array.from(table.querySelectorAll('thead th')).map((th) => th.textContent.trim());
    if (!headers.length) return;
    table.querySelectorAll('tbody tr').forEach((tr) => {
      Array.from(tr.children).forEach((cell, i) => {
        if (!cell.hasAttribute('data-label') && headers[i]) {
          cell.setAttribute('data-label', headers[i]);
        }
      });
    });
  });

  // 5. Sync aria-invalid with :user-invalid after interaction
  const syncAria = (el) => {
    if (!el.matches?.('input, select, textarea')) return;
    let invalid = false;
    try {
      invalid = el.matches(':user-invalid');
    } catch {
      invalid = false;
    }
    el.setAttribute('aria-invalid', invalid ? 'true' : 'false');
  };
  document.querySelectorAll('input, select, textarea').forEach((el) => {
    if (!el.hasAttribute('aria-invalid')) el.setAttribute('aria-invalid', 'false');
  });
  document.addEventListener('blur', (e) => syncAria(e.target), true);
  document.addEventListener('input', (e) => {
    if (e.target.getAttribute('aria-invalid') === 'true') syncAria(e.target);
  });
  document.addEventListener('invalid', (e) => {
    e.target.setAttribute('aria-invalid', 'true');
  }, true);

  // 6. Bulk attendance helper: Set all students to a status
  document.querySelectorAll('[data-mark-all]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const targetStatus = btn.getAttribute('data-mark-all');
      document
        .querySelectorAll(`input[type="radio"][value="${targetStatus}"]`)
        .forEach((radio) => {
          radio.checked = true;
        });
    });
  });

  // 7. Prevent accidental double form submission on POST forms
  document.querySelectorAll('form[method="post"], form[method="POST"]').forEach((form) => {
    form.addEventListener('submit', () => {
      const submitBtn = form.querySelector('button[type="submit"]:focus, button[type="submit"]');
      if (submitBtn && !submitBtn.dataset.allowRepeat) {
        setTimeout(() => {
          submitBtn.disabled = true;
          submitBtn.dataset.originalText = submitBtn.textContent;
          submitBtn.textContent = 'Processing...';
        }, 0);
        setTimeout(() => {
          submitBtn.disabled = false;
          if (submitBtn.dataset.originalText) {
            submitBtn.textContent = submitBtn.dataset.originalText;
          }
        }, 4000);
      }
    });
  });
});

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.progress-fill[data-progress]').forEach((bar) => {
    const pct = Math.max(0, Math.min(100, Number(bar.dataset.progress) || 0));
    bar.style.width = `${pct}%`;
  });
});
