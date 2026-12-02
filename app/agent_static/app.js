const messagePanel = document.getElementById('messagePanel');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const imageBtn = document.getElementById('imageBtn');
const labLink = document.getElementById('labLink');
const alertList = document.getElementById('alertList');
const alertBadge = document.getElementById('alertBadge');
const evidenceContent = document.getElementById('evidenceContent');
const profileApply = document.getElementById('profileApply');
const newSessionBtn = document.getElementById('newSession');
const profileToggle = document.getElementById('profileToggle');
const evidenceToggle = document.getElementById('evidenceToggle');
const profileDrawer = document.getElementById('profileDrawer');
const evidenceDrawer = document.getElementById('evidenceDrawer');
const drawerBackdrop = document.getElementById('drawerBackdrop');
const drawerAlertBadge = document.getElementById('drawerAlertBadge');

const sessionId = `session-${Date.now()}`;
let sessionAlerts = [];
let patientProfile = {
  age_years: 6,
  down_syndrome_type: 'Trisomy 21',
  development_stage: 'Early childhood',
  thyroid_status: '2024-03-01',
};

function isArabicText(text) {
  return /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]/.test(String(text || ''));
}

if (labLink && (window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost') && window.location.port === '8001') {
  labLink.href = `http://${window.location.hostname}:8000/`;
}

function renderStructuredDetails(container, details, isArabic) {
  if (!details || typeof details !== 'object') return;

  if (Array.isArray(details.recommendations) && details.recommendations.length) {
    const recWrap = document.createElement('div');
    recWrap.className = 'structured-block';
    const recTitle = document.createElement('strong');
    recTitle.className = 'structured-heading';
    recTitle.textContent = isArabic ? 'أنشطة وتوصيات مقترحة:' : 'Recommended activities:';
    recWrap.appendChild(recTitle);

    details.recommendations.forEach((rec) => {
      if (!rec || typeof rec !== 'object') return;
      const item = document.createElement('div');
      item.className = 'structured-card';
      const name = rec.activity || rec.title || '';
      const goal = rec.goal || '';
      const how = rec.how || rec.details || '';
      const freq = rec.frequency || '';
      if (name) {
        const h = document.createElement('div');
        h.className = 'structured-card-title';
        h.textContent = name;
        item.appendChild(h);
      }
      if (goal) {
        const g = document.createElement('div');
        g.textContent = (isArabic ? 'الهدف: ' : 'Goal: ') + goal;
        item.appendChild(g);
      }
      if (how) {
        const hw = document.createElement('div');
        hw.textContent = how;
        item.appendChild(hw);
      }
      if (freq) {
        const fq = document.createElement('div');
        fq.className = 'structured-subtle';
        fq.textContent = (isArabic ? 'التكرار: ' : 'Frequency: ') + freq;
        item.appendChild(fq);
      }
      recWrap.appendChild(item);
    });
    container.appendChild(recWrap);
  }

  if (details.specialist) {
    const specWrap = document.createElement('div');
    specWrap.className = 'structured-block';
    const specTitle = document.createElement('strong');
    specTitle.className = 'structured-heading';
    specTitle.textContent = (isArabic ? 'التخصص الطبي الموصى به: ' : 'Recommended specialist: ') + details.specialist;
    specWrap.appendChild(specTitle);
    if (details.reasoning) {
      const r = document.createElement('div');
      r.textContent = details.reasoning;
      specWrap.appendChild(r);
    }
    container.appendChild(specWrap);
  }

  if (Array.isArray(details.next_steps) && details.next_steps.length) {
    const stepsWrap = document.createElement('div');
    stepsWrap.className = 'structured-block';
    const stepsTitle = document.createElement('strong');
    stepsTitle.className = 'structured-heading';
    stepsTitle.textContent = isArabic ? 'الخطوات القادمة:' : 'Next steps:';
    stepsWrap.appendChild(stepsTitle);
    const ul = document.createElement('ul');
    ul.className = 'structured-list';
    details.next_steps.forEach((step) => {
      if (!step) return;
      const li = document.createElement('li');
      li.textContent = step;
      ul.appendChild(li);
    });
    stepsWrap.appendChild(ul);
    container.appendChild(stepsWrap);
  }
}

function renderMessage(role, content, extra = {}) {
  const message = document.createElement('div');
  const rtl = isArabicText(content);
  message.className = `message ${role}`;
  message.dir = rtl ? 'rtl' : 'ltr';
  if (extra.case === 'case_3') message.classList.add('warning');
  if (extra.case === 'case_4') message.classList.add('specialist');

  const text = document.createElement('div');
  text.dir = 'auto';
  text.textContent = content;
  message.appendChild(text);

  if (role === 'assistant' && extra.details) {
    renderStructuredDetails(message, extra.details, rtl);
  }

  if (extra.image_url) {
    const figure = document.createElement('figure');
    figure.className = 'generated-figure';
    const img = document.createElement('img');
    img.src = extra.image_url;
    img.alt = content || 'Generated supportive care illustration';
    img.className = 'generated-image';
    figure.appendChild(img);
    if (extra.image_prompt) {
      const cap = document.createElement('figcaption');
      cap.className = 'image-prompt-meta';
      cap.dir = 'ltr';
      cap.textContent = `Visual context (${extra.image_model || 'Hugging Face'}): ${extra.image_prompt}`;
      figure.appendChild(cap);
    }
    message.appendChild(figure);
  }

  if (extra.sources && extra.sources.length) {
    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.dir = 'ltr';
    meta.textContent = `${rtl ? 'المصادر / Sources' : 'Sources'}: ${extra.sources.map(sourceLabel).join(', ')}`;
    message.appendChild(meta);
    text.onclick = () => renderEvidence(extra.sources, content);
  }

  messagePanel.appendChild(message);
  messagePanel.scrollTop = messagePanel.scrollHeight;
}

function sourceLabel(source) {
  const title = source.title || source.filename || source.name || 'Guideline source';
  const year = source.year || source.publication_year;
  return year && year !== 'n/a' ? `${title} (${year})` : title;
}

function renderEvidence(sources, answerText) {
  evidenceContent.innerHTML = '';
  if (!sources || !sources.length) {
    evidenceContent.classList.add('empty');
    evidenceContent.innerHTML = '<p>No sources were returned for this response.</p>';
    return;
  }

  evidenceContent.classList.remove('empty');
  sources.forEach((source) => {
    const card = document.createElement('div');
    card.className = 'citation-card';
    const heading = document.createElement('h4');
    heading.textContent = sourceLabel(source);
    const page = document.createElement('p');
    page.textContent = `Page: ${source.page || source.page_label || source.section || 'section reference'}`;
    const confidence = document.createElement('p');
    confidence.textContent = `Confidence: ${source.confidence || 'low'}`;
    card.append(heading, page, confidence);
    evidenceContent.appendChild(card);
  });

  const answerCard = document.createElement('div');
  answerCard.className = 'citation-card';
  const summaryHeading = document.createElement('h4');
  summaryHeading.textContent = isArabicText(answerText) ? 'ملخص الإجابة' : 'Answer summary';
  const summaryBody = document.createElement('p');
  summaryBody.dir = 'auto';
  summaryBody.textContent = answerText;
  answerCard.append(summaryHeading, summaryBody);
  evidenceContent.appendChild(answerCard);
}

function renderAlertCount(count) {
  const badgeClass = `badge ${count > 0 ? 'warning' : 'neutral'}`;
  alertBadge.textContent = String(count);
  alertBadge.className = badgeClass;
  drawerAlertBadge.textContent = String(count);
  drawerAlertBadge.className = badgeClass;
}

async function fetchAlerts() {
  const response = await fetch('/agent/api/alerts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ profile: patientProfile, milestone_data: {}, session_id: sessionId }),
  });
  const data = await response.json();

  const alerts = [...(data.alerts || [])];
  const knownCodes = new Set(alerts.map((alert) => alert.code));
  sessionAlerts.forEach((alert) => {
    if (!knownCodes.has(alert.code)) alerts.push(alert);
  });

  alertList.innerHTML = '';
  renderAlertCount(alerts.length);

  if (!alerts.length) {
    alertList.innerHTML = '<div class="alert-item"><strong>No active alerts.</strong><div>Current profile is within the routine follow-up cadence.</div></div>';
    return;
  }

  alerts.forEach((alert) => {
    const item = document.createElement('div');
    item.className = `alert-item ${alert.severity === 'urgent' ? 'urgent' : ''}`;
    item.innerHTML = `
      <div class="alert-header">
        <strong>${alert.title}</strong>
        <span class="badge ${alert.severity === 'urgent' ? 'danger' : 'warning'}">${alert.severity}</span>
      </div>
      <div>${alert.message}</div>
    `;
    alertList.appendChild(item);
  });
}

async function sendMessage() {
  const message = messageInput.value.trim();
  if (!message || sendBtn.disabled) return;

  renderMessage('user', message);
  messageInput.value = '';
  sendBtn.disabled = true;
  sendBtn.textContent = 'Sending...';

  try {
    const response = await fetch('/agent/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message,
        session_id: sessionId,
        patient_profile: patientProfile,
        k: 5,
      }),
    });

    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || `Request failed (${response.status})`);
    }

    const result = data.result || {};
    if (data.case === 'case_3') {
      const title = result.title || 'Health alert';
      const code = `CHAT_HEALTH_ALERT:${title}`;
      if (!sessionAlerts.some((alert) => alert.code === code)) {
        sessionAlerts.push({
          code,
          title,
          message: result.answer || 'A health alert was flagged for this patient.',
          severity: result.urgency || 'watch',
        });
      }
      renderAlertCount(sessionAlerts.length);
    }
    if (result.answer) {
      renderMessage('assistant', result.answer, {
        case: data.case,
        sources: result.sources || [],
        image_url: result.image_url,
        image_prompt: result.image_prompt,
        image_model: result.image_model,
        details: result,
      });
    } else if (result.alert) {
      renderMessage('assistant', result.alert.answer, { case: 'case_3', sources: result.sources || result.alert.sources || [] });
    } else {
      renderMessage('assistant', JSON.stringify(result, null, 2), { case: data.case, sources: result.sources || [] });
    }

    await fetchAlerts();
  } catch (error) {
    renderMessage('assistant', `I couldn't send that query. ${error.message}`);
  } finally {
    sendBtn.disabled = false;
    sendBtn.textContent = 'Send';
    messageInput.focus();
  }
}

async function requestConversationImage() {
  if (!imageBtn || imageBtn.disabled) return;
  const userHint = messageInput.value.trim();
  const recentMessages = Array.from(messagePanel.querySelectorAll('.message.user'));
  const lastUserText = recentMessages.length ? recentMessages[recentMessages.length - 1].textContent : '';
  const useArabic = isArabicText(userHint) || (!userHint && isArabicText(lastUserText));

  if (userHint) {
    renderMessage('user', useArabic ? `توضيح بصري: ${userHint}` : `Illustrate: ${userHint}`);
    messageInput.value = '';
  } else {
    renderMessage('user', useArabic ? 'أنشئ صورة توضيحية بناءً على محادثتنا.' : 'Generate an illustration based on our conversation.');
  }

  imageBtn.disabled = true;
  const originalLabel = imageBtn.textContent;
  imageBtn.textContent = useArabic ? 'جارٍ إنشاء الصورة...' : 'Generating illustration...';

  try {
    const response = await fetch('/agent/api/image', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: sessionId,
        message: userHint,
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || `Image generation failed (${response.status})`);
    }
    renderMessage('assistant', data.caption || 'Here is an illustration based on our conversation:', {
      image_url: data.image_url,
      image_prompt: data.image_prompt,
      image_model: data.model,
      sources: [],
    });
  } catch (error) {
    renderMessage('assistant', `I couldn't generate an illustration right now: ${error.message}`);
  } finally {
    imageBtn.disabled = false;
    imageBtn.textContent = originalLabel;
  }
}

if (imageBtn) {
  imageBtn.addEventListener('click', requestConversationImage);
}

profileApply.addEventListener('click', () => {
  patientProfile = {
    age_years: Number(document.getElementById('ageYears').value || 0),
    down_syndrome_type: document.getElementById('dsType').value,
    development_stage: document.getElementById('developmentStage').value,
    thyroid_status: document.getElementById('thyroidStatus').value,
  };
  fetchAlerts();
});

newSessionBtn.addEventListener('click', () => {
  messagePanel.innerHTML = '';
  renderMessage('assistant', 'New session started. Ask about a screening question, a developmental plan, or a specialist referral.');
  fetchAlerts();
});

function openDrawer(drawer) {
  [profileDrawer, evidenceDrawer].forEach((item) => item.classList.remove('open'));
  drawer.classList.add('open');
  drawer.setAttribute('aria-hidden', 'false');
  drawerBackdrop.classList.add('visible');
}

function closeDrawers() {
  [profileDrawer, evidenceDrawer].forEach((item) => {
    item.classList.remove('open');
    item.setAttribute('aria-hidden', 'true');
  });
  drawerBackdrop.classList.remove('visible');
}

profileToggle.addEventListener('click', () => openDrawer(profileDrawer));
evidenceToggle.addEventListener('click', () => openDrawer(evidenceDrawer));
drawerBackdrop.addEventListener('click', closeDrawers);
document.querySelectorAll('[data-close-drawer]').forEach((button) => button.addEventListener('click', closeDrawers));
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') closeDrawers();
});
profileApply.addEventListener('click', closeDrawers);

document.querySelectorAll('.prompt-chip').forEach((chip) => {
  chip.addEventListener('click', () => {
    const promptText = chip.getAttribute('data-prompt') || '';
    if (!promptText) return;
    messageInput.value = promptText;
    sendMessage();
  });
});

sendBtn.addEventListener('click', sendMessage);
messageInput.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    sendMessage();
  }
});

fetchAlerts();
renderMessage('assistant', 'Welcome. I can answer health questions, recommend development-focused activities, flag overdue screenings, or suggest specialist referrals based on the patient profile.');
