(() => {
  'use strict';
  // CORS-mode fetch preserves Origin while no-referrer suppresses Referer. Native
  // navigation POSTs serialize Origin as null under this mandatory privacy policy.
  // Keep Django's Origin and CSRF checks intact; only same-origin actions are allowed.
  document.querySelectorAll('form[method="post"]').forEach(form => {
    if (form.hasAttribute('data-document-export')) return;
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (form.dataset.submitting) return;
      // Named controls such as "action" may shadow HTMLFormElement properties.
      const action = new URL(form.getAttribute('action') || location.href, location.href);
      if (action.origin !== location.origin) return;
      form.dataset.submitting = 'true';
      form.setAttribute('aria-busy', 'true');
      const previewWindow = form.hasAttribute('data-document-preview') ? window.open('about:blank', '_blank') : null;
      if (previewWindow) previewWindow.opener = null;
      try {
        const response = await fetch(action, {
          method: 'POST', mode: 'cors', credentials: 'same-origin',
          referrerPolicy: 'no-referrer', cache: 'no-store', body: new FormData(form),
        });
        if (new URL(response.url).origin !== location.origin) throw new Error('Invalid response origin');
        const disposition = response.headers.get('Content-Disposition') || '';
        if (form.hasAttribute('data-document-preview') && response.ok && (response.headers.get('Content-Type') || '').startsWith('application/pdf')) {
          const objectUrl = URL.createObjectURL(await response.blob());
          if (previewWindow) {
            previewWindow.location.replace(objectUrl);
          } else {
            const link = document.createElement('a');
            link.href = objectUrl;
            link.target = '_blank';
            link.rel = 'noopener';
            link.textContent = 'Abrir PDF autorizado';
            form.append(link);
            link.focus();
          }
          setTimeout(() => URL.revokeObjectURL(objectUrl), 60000);
        } else if (disposition.startsWith('attachment;')) {
          previewWindow?.close();
          if (!response.ok) throw new Error('Download unavailable');
          const objectUrl = URL.createObjectURL(await response.blob());
          const link = document.createElement('a');
          link.href = objectUrl;
          link.download = disposition.match(/filename="([A-Za-z0-9_.-]+)"/)?.[1] || 'descarga';
          link.click();
          setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
        } else {
          previewWindow?.close();
          if (!(response.headers.get('Content-Type') || '').startsWith('text/html')) throw new Error('Invalid response type');
          const html = await response.text();
          history.replaceState(null, '', new URL(response.url).pathname + new URL(response.url).search);
          // Render the server-owned full response, including fresh CSRF state. Sensitive
          // values remain in memory and are never persisted in browser storage or logs.
          document.open();
          document.write(html);
          document.close();
        }
      } catch {
        previewWindow?.close();
        let message = form.querySelector('[data-submit-error]');
        if (!message) {
          message = document.createElement('p');
          message.dataset.submitError = 'true';
          message.setAttribute('role', 'alert');
          form.append(message);
        }
        message.textContent = 'No pudimos confirmar el resultado. Sus datos siguen en pantalla; revise el estado antes de repetir la operación.';
      } finally {
        delete form.dataset.submitting;
        form.removeAttribute('aria-busy');
      }
    });
  });
  document.querySelectorAll('input[type="password"]').forEach(input => {
    const button = document.createElement('button');
    const label = document.querySelector(`label[for="${input.id}"]`)?.textContent.replace(/:$/, '') || 'dato protegido';
    button.type = 'button';
    button.className = 'secondary reveal-secret';
    button.setAttribute('aria-controls', input.id);
    button.setAttribute('aria-pressed', 'false');
    button.textContent = `Mostrar ${label.toLowerCase()}`;
    button.addEventListener('click', () => {
      const revealed = input.type === 'password';
      input.type = revealed ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(revealed));
      button.textContent = `${revealed ? 'Ocultar' : 'Mostrar'} ${label.toLowerCase()}`;
    });
    input.insertAdjacentElement('afterend', button);
  });
  const tokenField = document.querySelector('[data-link-token]');
  if (tokenField && window.location.hash) {
    const token = new URLSearchParams(window.location.hash.slice(1)).get('token');
    if (token && token.length <= 128) tokenField.value = token;
    history.replaceState(null, '', window.location.pathname);
  }
  const recoveryField = document.querySelector('[data-link-recovery]');
  if (recoveryField && window.location.hash) {
    const recovery = new URLSearchParams(window.location.hash.slice(1)).get('recovery');
    if (recovery && recovery.length <= 64) {
      recoveryField.value = recovery;
      const checkbox = document.getElementById('id_recovery');
      if (checkbox) checkbox.checked = true;
    }
    history.replaceState(null, '', window.location.pathname);
  }
  const error = document.querySelector('.error-summary');
  if (error) error.focus();
  const session = document.querySelector('[data-session-expiry]');
  if (session) {
    const warning = document.getElementById('session-warning');
    const expiry = Date.parse(session.dataset.sessionExpiry);
    let previous = '';
    const update = () => {
      const seconds = (expiry - Date.now()) / 1000;
      const text = seconds <= 0 ? 'La sesión venció. No envíe cambios sin volver a iniciar sesión.' :
        seconds <= 300 ? 'La sesión vencerá en menos de cinco minutos. Guarde sus cambios o confirme su identidad.' : '';
      if (text !== previous) { warning.textContent = text; previous = text; }
    };
    update();
    setInterval(update, 15000); // Local countdown only; it never renews server activity.
  }
  document.querySelectorAll('input[autocomplete="new-password"]').forEach(input => {
    const hint = document.createElement('p');
    hint.className = 'helptext';
    hint.id = `${input.id}-live-policy`;
    hint.setAttribute('aria-live', 'polite');
    input.insertAdjacentElement('afterend', hint);
    input.setAttribute('aria-describedby', `${input.getAttribute('aria-describedby') || ''} ${hint.id}`.trim());
    input.addEventListener('input', () => {
      const value = input.value;
      if (!value) { hint.textContent = ''; return; }
      const valid = value.length >= 12 && value.length <= 20 && /^[!-~]+$/.test(value) &&
        /[A-Z]/.test(value) && /[a-z]/.test(value) && /[0-9]/.test(value) &&
        (value.match(/[^A-Za-z0-9]/g) || []).length <= 2;
      hint.textContent = valid ? 'Composición básica completa. El servidor verificará secuencias, identidad y contraseñas comunes.' :
        'Revise longitud de 12–20, mayúscula, minúscula, dígito y máximo dos signos; sin espacios.';
    });
  });
})();
