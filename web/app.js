let students = [];
let currentStudent = null;
let currentIndex = 0;
let totalCount = 0;

let correctCount = 0;
let wrong = []; // { student, picked }

let activeClassId = null;
let classes = [];
let activeClassName = '';
let namesPerPhoto = 4;
let photosPerName = 4;
let quizFilter = 'full';
let quizWrongIds = [];

const MODE = {
  PHOTO_TO_NAME: 'PHOTO_TO_NAME',
  NAME_TO_PHOTO: 'NAME_TO_PHOTO',
};
let mode = null;

let backend = null;
let bridgeReady = false;
let selectedPdfPath = '';

function initBridge() {
  return new Promise((resolve, reject) => {
    if (!window.qt || !window.qt.webChannelTransport) {
      reject(new Error('Qt WebChannel not available'));
      return;
    }
    new QWebChannel(window.qt.webChannelTransport, (channel) => {
      backend = channel.objects.backend;
      bridgeReady = true;
      resolve();
    });
  });
}

function callBridge(method, ...args) {
  return new Promise((resolve, reject) => {
    if (!bridgeReady || !backend || !backend[method]) {
      reject(new Error('bridge not ready'));
      return;
    }
    backend[method](...args, (result) => resolve(result));
  });
}

const homeView = document.getElementById('homeView');
const classListEl = document.getElementById('classList');
const createClassBtn = document.getElementById('createClassBtn');

const processView = document.getElementById('processView');
const classNameInput = document.getElementById('classNameInput');
const pdfInput = document.getElementById('pdfInput');
const fileBtn = document.getElementById('fileBtn');
const processBtn = document.getElementById('processBtn');
const startBtn = document.getElementById('startBtn');
const fileNameEl = document.getElementById('fileName');
const processToast = document.getElementById('processToast');
const backToHomeFromProcess = document.getElementById('backToHomeFromProcess');
const classNameSection = document.getElementById('classNameSection');
const logoBadge = document.querySelector('.logoBadge');
const instructionsToggle = document.getElementById('instructionsToggle');
const instructionsDrawer = document.getElementById('instructionsDrawer');

const modeView = document.getElementById('modeView');
const modePhotoNameBtn = document.getElementById('modePhotoName');
const modeNamePhotoBtn = document.getElementById('modeNamePhoto');
const backToHomeFromMode = document.getElementById('backToHomeFromMode');

const photoFrame = document.getElementById('photoFrame');
const photoEl = document.getElementById('photo');
const answersEl = document.getElementById('answers');
const toastEl = document.getElementById('toast');
const promptTitleEl = document.getElementById('promptTitle');
const promptSubEl = document.getElementById('promptSub');
const nameTargetEl = document.getElementById('nameTarget');
const quizClassNameEl = document.getElementById('quizClassName');

const progressEl = document.getElementById('progress');
const correctEl = document.getElementById('correct');
const hudEl = document.getElementById('hud');

const quizView = document.getElementById('quizView');
const endView = document.getElementById('endView');
const endStats = document.getElementById('endStats');
const endList = document.getElementById('endList');
const confettiContainer = document.getElementById('confettiContainer');
const restartBtn = document.getElementById('restartBtn');
const endHomeBtn = document.getElementById('endHomeBtn');
const quizBackBtn = document.getElementById('quizBackBtn');
const modalOverlay = document.getElementById('modalOverlay');
const modalTitle = document.getElementById('modalTitle');
const modalBody = document.getElementById('modalBody');
const modalCancelBtn = document.getElementById('modalCancelBtn');
const modalConfirmBtn = document.getElementById('modalConfirmBtn');
const settingsBtn = document.getElementById('settingsBtn');
const aboutBtn = document.getElementById('aboutBtn');

let lock = false;
let processReady = false;
let pendingAction = null;
let lastFocusedEl = null;

function setProcessToast(msg, type) {
  processToast.textContent = msg || '';
  processToast.className = 'toast' + (type ? ` ${type}` : '');
}
function shuffle(a) {
  return a.slice().sort(() => Math.random() - 0.5);
}
function fullName(s) {
  return `${s.first_name} ${s.last_name}`.trim();
}

const POSITIVE_AFFIRMATIONS = [
  'Nicely done',
  'Ka pai',
  'Excellent',
  'Brilliant',
  'Good stuff',
  'Tu meke',
  'Sweet as',
  'Awesome',
  'Great job',
  'Legend',
  'Crushed it',
  'On point',
];

function randomAffirmation() {
  return POSITIVE_AFFIRMATIONS[
    Math.floor(Math.random() * POSITIVE_AFFIRMATIONS.length)
  ];
}

async function saveWrongList() {
  if (!activeClassId) return;
  const ids = Array.from(
    new Set(
      wrong
        .map((w) => w?.student?.student_id)
        .filter((id) => id !== undefined && id !== null)
        .map((id) => `${id}`),
    ),
  );
  try {
    await callBridge('saveWrong', activeClassId, ids);
  } catch (e) {
    return;
  }
}

function setClassInfoPreview() {}

if (instructionsToggle && instructionsDrawer) {
  instructionsToggle.addEventListener('click', () => {
    const isOpen = instructionsToggle.classList.toggle('open');
    instructionsDrawer.classList.toggle('hidden', !isOpen);
  });
}

function setToast(msg, type) {
  toastEl.textContent = msg || '';
  toastEl.className = 'toast' + (type ? ` ${type}` : '');
}

function setActiveClassName(name) {
  activeClassName = (name || '').trim();
  if (!quizClassNameEl) return;
  quizClassNameEl.textContent = activeClassName;
  quizClassNameEl.classList.toggle('hidden', !activeClassName);
}

function clearConfetti() {
  if (!confettiContainer) return;
  confettiContainer.innerHTML = '';
  confettiContainer.classList.add('hidden');
}

function launchConfetti() {
  if (!confettiContainer) return;
  const colors = [
    '#f97316',
    '#eab308',
    '#22c55e',
    '#0ea5e9',
    '#8b5cf6',
    '#ec4899',
  ];
  const count = 90;
  confettiContainer.innerHTML = '';
  confettiContainer.classList.remove('hidden');

  for (let i = 0; i < count; i += 1) {
    const piece = document.createElement('div');
    piece.className = 'confettiPiece';
    const size = 6 + Math.random() * 6;
    const height = size * (1.2 + Math.random());
    const left = Math.random() * 100;
    const drift = Math.round((Math.random() - 0.5) * 120);
    const rotation = Math.round(Math.random() * 360);
    const duration = (2.6 + Math.random() * 1.8).toFixed(2);
    const delay = (Math.random() * 0.4).toFixed(2);

    piece.style.left = `${left}%`;
    piece.style.width = `${size}px`;
    piece.style.height = `${height}px`;
    piece.style.background = colors[i % colors.length];
    piece.style.setProperty('--x-drift', `${drift}px`);
    piece.style.setProperty('--rot', `${rotation}deg`);
    piece.style.setProperty('--dur', `${duration}s`);
    piece.style.animationDelay = `${delay}s`;

    confettiContainer.appendChild(piece);
  }
}

function updateHud(progressIndex = currentIndex) {
  progressEl.textContent = `${progressIndex}/${totalCount}`;
  correctEl.textContent = `${correctCount}`;
}

function setAnswersDisabled(disabled) {
  const buttons = answersEl.querySelectorAll('button');
  buttons.forEach((btn) => {
    btn.disabled = !!disabled;
  });
}

function buildOptions(current) {
  return buildOptionsWithCount(current, photosPerName);
}

function clampNamesCount(value) {
  if (!Number.isFinite(value)) return 4;
  return Math.max(2, Math.min(8, value));
}

function clampPhotosCount(value) {
  if (!Number.isFinite(value)) return 4;
  return Math.max(2, Math.min(8, value));
}

function buildOptionsWithCount(current, count) {
  const desired = clampNamesCount(count);
  const pool = students.filter((s) => s.student_id !== current.student_id);
  const wrongCount = Math.min(desired - 1, pool.length);
  const wrongOptions = shuffle(pool).slice(0, wrongCount);
  return shuffle([current, ...wrongOptions]);
}

async function showQuestion() {
  lock = false;
  setToast('', '');
  answersEl.innerHTML = '';

  let res;
  try {
    res = await callBridge('nextStudent');
  } catch (e) {
    setToast('quiz error', 'bad');
    return;
  }
  if (res?.done) {
    updateHud(totalCount);
    showResults();
    return;
  }

  const current = res.student || {};
  currentStudent = current;
  currentIndex = res.index || currentIndex + 1;
  totalCount = res.total || totalCount;

  const options =
    mode === MODE.PHOTO_TO_NAME
      ? buildOptionsWithCount(current, namesPerPhoto)
      : buildOptions(current);

  if (mode === MODE.PHOTO_TO_NAME) {
    photoFrame.classList.remove('hidden');
    nameTargetEl.classList.add('hidden');
    nameTargetEl.textContent = '';
    answersEl.classList.remove('photoGrid');
    promptTitleEl.textContent = '\u00A0';
    promptSubEl.textContent = '\u00A0';
    if (quizClassNameEl)
      quizClassNameEl.classList.toggle('hidden', !activeClassName);
    photoEl.src = res.imagePath || current.photo_path || '';

    options.forEach((opt) => {
      const btn = document.createElement('button');
      btn.dataset.studentId = `${opt.student_id}`;
      btn.textContent = fullName(opt);
      btn.onclick = () => handleGuess(btn, opt, current);
      answersEl.appendChild(btn);
    });
  } else {
    photoFrame.classList.add('hidden');
    nameTargetEl.classList.remove('hidden');
    nameTargetEl.textContent = fullName(current);
    answersEl.classList.add('photoGrid');
    promptTitleEl.textContent = '\u00A0';
    promptSubEl.textContent = '\u00A0';
    if (quizClassNameEl) quizClassNameEl.classList.add('hidden');

    options.forEach((opt) => {
      const btn = document.createElement('button');
      btn.className = 'photoOption';
      btn.dataset.studentId = `${opt.student_id}`;
      const img = document.createElement('img');
      img.src = opt.photo_path || '';
      img.alt = 'student photo';
      btn.appendChild(img);
      btn.onclick = () => handleGuess(btn, opt, current);
      answersEl.appendChild(btn);
    });
  }

  updateHud(currentIndex);
}

async function handleGuess(btn, picked, current) {
  if (lock) return;
  lock = true;
  setAnswersDisabled(true);

  let res;
  try {
    res = await callBridge('checkAnswer', fullName(picked));
  } catch (e) {
    setToast('check failed', 'bad');
    lock = false;
    setAnswersDisabled(false);
    return;
  }
  const correct = !!res?.correct;

  if (correct) {
    btn.classList.add('good');
    if (mode === MODE.NAME_TO_PHOTO) {
      const correctBtn = answersEl.querySelector(
        `[data-student-id="${current.student_id}"]`,
      );
      const options = answersEl.querySelectorAll('.photoOption');
      options.forEach((opt) => {
        if (opt === correctBtn) {
          opt.classList.add('correct');
          opt.classList.add('good');
        } else {
          opt.classList.add('dim');
        }
      });
    }
    setToast(randomAffirmation(), 'good');
    const score = res?.score || (await callBridge('getScore'));
    correctCount = score?.correct || 0;
    updateHud(currentIndex);
    setTimeout(next, 900);
  } else {
    btn.classList.add('bad');
    if (mode === MODE.NAME_TO_PHOTO) {
      const correctBtn = answersEl.querySelector(
        `[data-student-id="${current.student_id}"]`,
      );
      const options = answersEl.querySelectorAll('.photoOption');
      options.forEach((opt) => {
        if (opt === correctBtn) {
          opt.classList.add('correct');
          opt.classList.add('good');
        } else {
          opt.classList.add('dim');
        }
      });
      setToast('nope. it was the highlighted image.', 'bad');
    } else {
      const correctBtn = answersEl.querySelector(
        `[data-student-id="${current.student_id}"]`,
      );
      if (correctBtn) correctBtn.classList.add('answerCorrect');
      setToast(`nope. it was ${fullName(current)}.`, 'bad');
    }
    wrong.push({ student: current, picked: fullName(picked) });
    const score = res?.score || (await callBridge('getScore'));
    correctCount = score?.correct || 0;
    updateHud(currentIndex);
    setTimeout(next, 1700);
  }
}

function next() {
  showQuestion();
}

function encouragement(pct) {
  if (pct === 100) return 'Absolute weapon. Perfect run.';
  if (pct >= 90) return 'That’s seriously strong. Nearly flawless.';
  if (pct >= 75) return 'Solid work. You’re getting there fast.';
  if (pct >= 50) return 'Not bad. A few more runs and you’ll crush it.';
  return 'Rough start, but that’s the point. Run it again and you’ll jump heaps.';
}

async function showResults() {
  quizView.classList.add('hidden');
  endView.classList.remove('hidden');
  hudEl.classList.add('hidden');
  if (logoBadge) logoBadge.classList.add('hidden');

  const total = totalCount;
  const pct = total ? Math.round((correctCount / total) * 100) : 0;

  endStats.textContent = `Correct ${correctCount} out of ${total}. Accuracy ${pct}%. ${encouragement(pct)}`;

  if (pct === 100) {
    launchConfetti();
  } else {
    clearConfetti();
  }

  if (wrong.length === 0) {
    endList.innerHTML = `<div class="endRow"><span class="badge">clean</span> No misses. You’re done.</div>`;
  } else {
    endList.innerHTML = '';
    wrong.forEach((w) => {
      const row = document.createElement('div');
      row.className = 'endRow';
      row.innerHTML = `
        <span class="badge">miss</span>
        <div>
          <div><b>${fullName(w.student)}</b></div>
          <div style="color:var(--muted);font-weight:800">you picked ${w.picked}</div>
        </div>
      `;
      endList.appendChild(row);
    });
  }

  await saveWrongList();
  await postResults(pct, total, correctCount, mode);
}

function resetRun() {
  currentStudent = null;
  currentIndex = 0;
  totalCount = 0;
  correctCount = 0;
  wrong = [];
  lock = false;
}

function showHomeView() {
  hudEl.classList.add('hidden');
  homeView.classList.remove('hidden');
  processView.classList.add('hidden');
  modeView.classList.add('hidden');
  quizView.classList.add('hidden');
  endView.classList.add('hidden');
  if (logoBadge) logoBadge.classList.remove('hidden');
  clearConfetti();
  updateHud(0);
}

function showProcessView() {
  hudEl.classList.add('hidden');
  homeView.classList.add('hidden');
  processView.classList.remove('hidden');
  modeView.classList.add('hidden');
  quizView.classList.add('hidden');
  endView.classList.add('hidden');
  if (logoBadge) logoBadge.classList.add('hidden');
  clearConfetti();
  classNameSection.classList.add('hidden');
  setClassInfoPreview();
  processReady = false;
  startBtn.disabled = true;
  startBtn.classList.remove('primaryBtn');
  processBtn.classList.remove('primaryBtn');
  fileBtn.classList.remove('secondary');
  fileNameEl.textContent = 'No file chosen';
  selectedPdfPath = '';
  quizFilter = 'full';
  quizWrongIds = [];
  updateHud(0);
}

function showModeView() {
  hudEl.classList.add('hidden');
  homeView.classList.add('hidden');
  processView.classList.add('hidden');
  modeView.classList.remove('hidden');
  quizView.classList.add('hidden');
  endView.classList.add('hidden');
  if (logoBadge) logoBadge.classList.add('hidden');
  updateHud(0);
}

async function start() {
  hudEl.classList.remove('hidden');
  resetRun();
  if (quizFilter === 'wrong') {
    await callBridge('resetQuizWithIds', quizWrongIds || []);
  } else {
    await callBridge('resetQuiz');
  }
  quizView.classList.remove('hidden');
  modeView.classList.add('hidden');
  endView.classList.add('hidden');
  if (logoBadge) logoBadge.classList.add('hidden');
  clearConfetti();
  showQuestion();
}

function goHome() {
  activeClassId = null;
  setActiveClassName('');
  students = [];
  currentStudent = null;
  currentIndex = 0;
  totalCount = 0;
  correctCount = 0;
  wrong = [];
  mode = null;
  quizFilter = 'full';
  quizWrongIds = [];
  setToast('', '');
  classNameInput.value = '';
  pdfInput.value = '';
  selectedPdfPath = '';
  classNameSection.classList.add('hidden');
  setClassInfoPreview();
  processBtn.disabled = true;
  processReady = false;
  startBtn.disabled = true;
  startBtn.classList.remove('primaryBtn');
  processBtn.classList.remove('primaryBtn');
  fileBtn.classList.remove('secondary');
  fileNameEl.textContent = 'No file chosen';
  updateHud(0);
  showHomeView();
  refreshClasses();
}

function renderClasses() {
  classListEl.innerHTML = '';
  if (classes.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'emptyState';
    empty.textContent = 'No classes yet. Process a PDF to get started.';
    classListEl.appendChild(empty);
    return;
  }

  classes.forEach((c) => {
    const card = document.createElement('div');
    card.className = 'classCard';
    const left = document.createElement('div');
    left.innerHTML = `
      <div class="className">${c.class_name}</div>
      <div class="classMeta">${c.student_count} students • best ${c.best_accuracy}%</div>
    `;
    const actions = document.createElement('div');
    actions.className = 'cardActions';

    const playBtn = document.createElement('button');
    playBtn.className = 'smallBtn primaryBtn';
    playBtn.textContent = c.has_results ? 'Full Class' : 'Start Quiz';
    playBtn.onclick = () => playClass(c.class_id, { onlyWrong: false });

    let wrongBtn = null;
    if (c.has_results) {
      wrongBtn = document.createElement('button');
      wrongBtn.className = 'smallBtn primaryBtn';
      wrongBtn.textContent = 'Only Wrong';
      wrongBtn.disabled = !c.wrong_count;
      wrongBtn.onclick = () => playClass(c.class_id, { onlyWrong: true });
    }

    const renameBtn = document.createElement('button');
    renameBtn.className = 'smallBtn moreBtn';
    renameBtn.textContent = 'Rename';
    renameBtn.onclick = () => {
      openRenameModal(c);
    };

    const deleteBtn = document.createElement('button');
    deleteBtn.className = 'smallBtn dangerBtn';
    deleteBtn.textContent = 'Delete';
    deleteBtn.onclick = () => {
      openConfirmModal({
        title: 'Delete class?',
        body: `Delete ${c.class_name} and all its contents? This cannot be undone.`,
        confirmText: 'Delete',
        danger: true,
        onConfirm: async () => {
          try {
            const res = await callBridge('deleteClass', c.class_id);
            if (!res?.ok) throw new Error('delete failed');
            refreshClasses();
          } catch (e) {
            setProcessToast('could not delete class', 'bad');
            throw e;
          }
        },
      });
    };

    const dotsBtn = document.createElement('button');
    dotsBtn.className = 'dotsBtn';
    dotsBtn.setAttribute('aria-label', 'More actions');
    dotsBtn.textContent = '⋯';
    dotsBtn.onclick = () => {
      actions.classList.toggle('reveal');
    };

    actions.appendChild(playBtn);
    if (wrongBtn) actions.appendChild(wrongBtn);
    actions.appendChild(renameBtn);
    actions.appendChild(deleteBtn);
    actions.appendChild(dotsBtn);

    card.appendChild(left);
    card.appendChild(actions);
    classListEl.appendChild(card);
  });
}

function openConfirmModal({ title, body, confirmText, danger, onConfirm }) {
  pendingAction = { onConfirm };
  modalTitle.textContent = title || '';
  modalConfirmBtn.classList.remove('hidden');
  modalCancelBtn.classList.remove('hidden');
  if (typeof body === 'string') {
    modalBody.textContent = body || '';
  } else {
    modalBody.innerHTML = '';
    if (body) modalBody.appendChild(body);
  }
  modalConfirmBtn.textContent = confirmText || 'Confirm';
  modalCancelBtn.textContent = 'Cancel';
  if (danger) {
    modalConfirmBtn.classList.add('dangerBtn');
    modalConfirmBtn.classList.remove('primaryBtn');
  } else {
    modalConfirmBtn.classList.remove('dangerBtn');
    modalConfirmBtn.classList.add('primaryBtn');
  }
  lastFocusedEl = document.activeElement;
  modalOverlay.classList.remove('hidden');
  modalOverlay.setAttribute('aria-hidden', 'false');
  const focusTarget = modalConfirmBtn || modalCancelBtn;
  if (focusTarget) focusTarget.focus();
}

function openRenameModal(classItem) {
  const input = document.createElement('input');
  input.className = 'inputField';
  input.type = 'text';
  input.placeholder = 'Class name';
  input.value = classItem?.class_name || '';
  const wrapper = document.createElement('div');
  wrapper.appendChild(input);
  openConfirmModal({
    title: 'Rename class',
    body: wrapper,
    confirmText: 'Save',
    danger: false,
    onConfirm: async () => {
      const nextName = input.value.trim();
      if (!nextName) {
        setProcessToast('class name is required', 'bad');
        return;
      }
      const res = await callBridge('renameClass', classItem.class_id, nextName);
      if (!res?.ok) {
        setProcessToast('rename failed', 'bad');
        return;
      }
      refreshClasses();
    },
  });
  setTimeout(() => {
    input.focus();
    input.select();
  }, 0);
}

function openSettingsModal() {
  modalTitle.textContent = 'Settings';
  modalConfirmBtn.classList.remove('hidden');
  modalCancelBtn.classList.remove('hidden');
  modalBody.innerHTML = `
    <div class="settingsRow">
      <div>How many names listed per photo?</div>
      <div class="settingsValue" id="namesCountValue">${namesPerPhoto}</div>
      <input
        id="namesCountRange"
        class="settingsRange"
        type="range"
        min="2"
        max="8"
        step="1"
        value="${namesPerPhoto}"
      />
    </div>
    <div class="settingsRow">
      <div>How many photos listed per name?</div>
      <div class="settingsValue" id="photosCountValue">${photosPerName}</div>
      <input
        id="photosCountRange"
        class="settingsRange"
        type="range"
        min="2"
        max="8"
        step="1"
        value="${photosPerName}"
      />
    </div>
  `;
  modalConfirmBtn.textContent = 'Save';
  modalConfirmBtn.classList.remove('dangerBtn');
  modalConfirmBtn.classList.add('primaryBtn');
  modalCancelBtn.textContent = 'Close';
  pendingAction = {
    onConfirm: () => {
      const range = document.getElementById('namesCountRange');
      const valueEl = document.getElementById('namesCountValue');
      const value = clampNamesCount(Number(range?.value || namesPerPhoto));
      namesPerPhoto = value;
      if (valueEl) valueEl.textContent = `${value}`;
      const photosRange = document.getElementById('photosCountRange');
      const photosValueEl = document.getElementById('photosCountValue');
      const photosValue = clampPhotosCount(
        Number(photosRange?.value || photosPerName),
      );
      photosPerName = photosValue;
      if (photosValueEl) photosValueEl.textContent = `${photosValue}`;
    },
  };
  const range = document.getElementById('namesCountRange');
  const valueEl = document.getElementById('namesCountValue');
  if (range && valueEl) {
    range.addEventListener('input', () => {
      const value = clampNamesCount(Number(range.value));
      valueEl.textContent = `${value}`;
    });
  }
  const photosRange = document.getElementById('photosCountRange');
  const photosValueEl = document.getElementById('photosCountValue');
  if (photosRange && photosValueEl) {
    photosRange.addEventListener('input', () => {
      const value = clampPhotosCount(Number(photosRange.value));
      photosValueEl.textContent = `${value}`;
    });
  }
  lastFocusedEl = document.activeElement;
  modalOverlay.classList.remove('hidden');
  modalOverlay.setAttribute('aria-hidden', 'false');
  modalConfirmBtn.focus();
}

function openAboutModal() {
  modalTitle.textContent = 'About the developer';
  modalBody.innerHTML = `
    <div class="aboutIntro">
      Thanks for using Class Quiz. This tool was built to help teachers turn
      class lists into friendly, fast practice quizzes.
    </div>
    <div class="aboutMeta">
      <div>Developer: <strong>Will McIntosh</strong></div>
      <div>Location: <strong>Auckland, NZ</strong></div>
      <div>Contact: <strong>will@wmm.co.nz</strong></div>
    </div>
    <div class="aboutLinks">
      <a class="aboutLink" href="classquiz.co.nz/about.html">About</a>
      <a class="aboutLink" href="classquiz.co.nz/privacy.html">Privacy</a>
      <a class="aboutLink" href="classquiz.co.nz/terms.html">Terms</a>
    </div>
  `;
  modalConfirmBtn.classList.add('hidden');
  modalCancelBtn.textContent = 'Close';
  lastFocusedEl = document.activeElement;
  modalOverlay.classList.remove('hidden');
  modalOverlay.setAttribute('aria-hidden', 'false');
  modalCancelBtn.focus();
}

function closeModal() {
  modalOverlay.classList.add('hidden');
  modalOverlay.setAttribute('aria-hidden', 'true');
  pendingAction = null;
  if (lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
    lastFocusedEl.focus();
  }
  lastFocusedEl = null;
}

async function refreshClasses() {
  try {
    classes = (await callBridge('listClasses')) || [];
  } catch (e) {
    classes = [];
  }
  renderClasses();
}

async function loadClassStudents(classId) {
  students = (await callBridge('getStudents', classId)) || [];
}

async function playClass(classId, options = {}) {
  try {
    activeClassId = classId;
    const picked = classes.find((c) => c.class_id === classId);
    setActiveClassName(picked?.class_name || '');
    await loadClassStudents(classId);
    if (options.onlyWrong) {
      quizFilter = 'wrong';
      quizWrongIds = (await callBridge('getWrongIds', classId)) || [];
    } else {
      quizFilter = 'full';
      quizWrongIds = [];
    }
    showModeView();
  } catch (e) {
    setUploadToast('could not load class', 'bad');
  }
}

async function postResults(accuracy, total, correct, modeValue) {
  if (!activeClassId) return;
  try {
    await callBridge(
      'postResults',
      activeClassId,
      accuracy,
      total,
      correct,
      modeValue,
    );
  } catch (e) {
    return;
  } finally {
    refreshClasses();
  }
}

restartBtn.onclick = async () => {
  resetRun();
  if (quizFilter === 'wrong') {
    await callBridge('resetQuizWithIds', quizWrongIds || []);
  } else {
    await callBridge('resetQuiz');
  }
  showModeView();
};

async function init() {
  try {
    await initBridge();
  } catch (e) {
    setProcessToast('bridge unavailable', 'bad');
  }

  pdfInput.disabled = true;
  await refreshClasses();
  showHomeView();

  createClassBtn.onclick = () => {
    classNameInput.value = '';
    pdfInput.value = '';
    selectedPdfPath = '';
    setProcessToast('', '');
    classNameSection.classList.add('hidden');
    setClassInfoPreview();
    processBtn.disabled = true;
    processReady = false;
    startBtn.disabled = true;
    startBtn.classList.remove('primaryBtn');
    processBtn.classList.remove('primaryBtn');
    fileBtn.classList.remove('secondary');
    fileNameEl.textContent = 'No file chosen';
    showProcessView();
  };

  backToHomeFromProcess.onclick = () => {
    openConfirmModal({
      title: 'Return home?',
      body: 'Your current progress will be reset if you go home.',
      confirmText: 'Go home',
      danger: false,
      onConfirm: () => {
        goHome();
      },
    });
  };
  backToHomeFromMode.onclick = () => {
    openConfirmModal({
      title: 'Return home?',
      body: 'Your current progress will be reset if you go home.',
      confirmText: 'Go home',
      danger: false,
      onConfirm: () => {
        goHome();
      },
    });
  };
  quizBackBtn.onclick = () => {
    openConfirmModal({
      title: 'Return home?',
      body: 'Your current progress will be reset if you go home.',
      confirmText: 'Go home',
      danger: false,
      onConfirm: () => {
        goHome();
      },
    });
  };
  endHomeBtn.onclick = () => {
    openConfirmModal({
      title: 'Return home?',
      body: 'Your current progress will be reset if you go home.',
      confirmText: 'Go home',
      danger: false,
      onConfirm: () => {
        goHome();
      },
    });
  };

  modalCancelBtn.onclick = closeModal;
  modalOverlay.onclick = (e) => {
    if (e.target === modalOverlay) closeModal();
  };
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !modalOverlay.classList.contains('hidden')) {
      closeModal();
    }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab' || modalOverlay.classList.contains('hidden')) return;
    const focusables = modalOverlay.querySelectorAll(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    );
    if (focusables.length === 0) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  });
  modalConfirmBtn.onclick = async () => {
    if (!pendingAction || !pendingAction.onConfirm) return;
    try {
      await pendingAction.onConfirm();
    } catch (e) {
      setProcessToast('action failed', 'bad');
    } finally {
      closeModal();
    }
  };

  if (settingsBtn) {
    settingsBtn.onclick = () => {
      openSettingsModal();
    };
  }

  if (aboutBtn) {
    aboutBtn.onclick = () => {
      openAboutModal();
    };
  }

  processBtn.onclick = async () => {
    const className = classNameInput.value.trim();

    if (!className) {
      setProcessToast('class name is required', 'bad');
      return;
    }
    if (!selectedPdfPath) {
      setProcessToast('pick a pdf first', 'bad');
      return;
    }

    setProcessToast('processing...', '');
    processBtn.disabled = true;
    processReady = false;
    startBtn.disabled = true;
    startBtn.classList.remove('primaryBtn');

    try {
      const data = await callBridge(
        'loadClassWithName',
        selectedPdfPath,
        className,
      );
      if (data?.error) throw new Error(data.error || 'processing failed');

      activeClassId = data.class_id;
      setActiveClassName(data.class_name || className);
      students = data.students || [];

      processReady = true;
      startBtn.disabled = false;
      startBtn.classList.add('primaryBtn');
      processBtn.classList.remove('primaryBtn');
      setProcessToast('processed. ready to start.', 'good');
      refreshClasses();
    } catch (e) {
      classNameSection.classList.add('hidden');
      classNameInput.value = '';
      setClassInfoPreview(null);
      processReady = false;
      startBtn.disabled = true;
      startBtn.classList.remove('primaryBtn');
      setProcessToast(
        'error processing pdf. Make sure you selected a Photos class list PDF from Kamar.',
        'bad',
      );
    } finally {
      updateProcessEnabled();
    }
  };

  function updateProcessEnabled() {
    processBtn.disabled = !selectedPdfPath;
  }

  classNameInput.addEventListener('input', () => {
    processReady = false;
    startBtn.disabled = true;
    startBtn.classList.remove('primaryBtn');
    if (selectedPdfPath) {
      processBtn.classList.add('primaryBtn');
    } else {
      processBtn.classList.remove('primaryBtn');
    }
    updateProcessEnabled();
  });

  startBtn.onclick = () => {
    if (!processReady) return;
    showModeView();
  };

  fileBtn.onclick = async (e) => {
    if (e?.preventDefault) e.preventDefault();
    setProcessToast('', '');

    let pickedPath = '';
    try {
      pickedPath = await callBridge('pickPdf');
    } catch (err) {
      pickedPath = '';
    }

    if (!pickedPath) {
      selectedPdfPath = '';
      fileNameEl.textContent = 'No file chosen';
      classNameSection.classList.add('hidden');
      classNameInput.value = '';
      setClassInfoPreview(null);
      processBtn.disabled = true;
      processReady = false;
      startBtn.disabled = true;
      startBtn.classList.remove('primaryBtn');
      processBtn.classList.remove('primaryBtn');
      fileBtn.classList.remove('secondary');
      return;
    }

    selectedPdfPath = pickedPath;
    const baseName = pickedPath.split(/[/\\\\]/).pop() || pickedPath;
    fileNameEl.textContent = baseName;
    fileBtn.classList.add('secondary');
    processBtn.classList.add('primaryBtn');
    classNameInput.value = '';
    processBtn.disabled = true;
    processReady = false;
    startBtn.disabled = true;
    startBtn.classList.remove('primaryBtn');

    const fallback = `Class-${new Date().getFullYear()}`;

    try {
      const data = await callBridge('suggestName', selectedPdfPath);
      const suggestion = (data?.suggestion || '').trim() || fallback;
      classNameInput.value = suggestion;
      setClassInfoPreview();
      classNameSection.classList.remove('hidden');
    } catch (e2) {
      classNameSection.classList.add('hidden');
      classNameInput.value = '';
      setClassInfoPreview();
      setProcessToast(
        'error processing pdf. Make sure you selected a Photos class list PDF from Kamar.',
        'bad',
      );
    } finally {
      updateProcessEnabled();
    }
  };

  modePhotoNameBtn.onclick = () => {
    mode = MODE.PHOTO_TO_NAME;
    start();
  };

  modeNamePhotoBtn.onclick = () => {
    mode = MODE.NAME_TO_PHOTO;
    start();
  };
}

init();
