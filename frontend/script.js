const API = "http://127.0.0.1:5000";
const EXCHANGE_LIMIT = 10;

const languages = [
  ["English","United States","flags/us.svg"],
  ["French","France","flags/fr.svg"],
  ["Spanish","Spain","flags/es.svg"],
  ["Hindi","India","flags/in.svg"],
  ["Japanese","Japan","flags/jp.svg"],
  ["German","Germany","flags/de.svg"],
  ["Telugu","India","flags/in.svg"],
  ["Tamil","India","flags/in.svg"]
];
const scenarios = [
  ["Ordering Food at a Restaurant","🍽️"], ["Asking for Directions","🗺️"],
  ["Job Interview","💼"], ["Shopping at a Market","🛍️"],
  ["Hotel Check-in","🏨"], ["Visiting a Doctor","🏥"]
];

let selectedLanguage = null;
let selectedScenario = null;
let sessionId = null;
let mediaRecorder = null;
let audioChunks = [];
let recordedBlob = null;
let audioContext = null;
let currentAudio = null;
let audioObjectUrl = null;

function el(id) { return document.getElementById(id); }

function showToast(message) {
  const toast = el("toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => toast.classList.add("hidden"), 5000);
}

function setLoading(text, visible) {
  el("loadingText").textContent = text;
  el("loadingOverlay").classList.toggle("hidden", !visible);
}

function headerText(response, name) {
  const value = response.headers.get(name);
  return value ? decodeURIComponent(value) : null;
}

function renderOptions() {
  el("languageGrid").innerHTML = languages.map(([name, country, flag]) =>
    `<button class="option-card language-card" data-language="${name}" aria-pressed="false">
      <span class="flag-tile"><img class="flag-image" src="${flag}" alt="${country} flag" loading="lazy"></span>
      <span class="language-name">${name}</span>
      <span class="language-country">${country}</span>
      <span class="language-check" aria-hidden="true">✓</span>
    </button>`
  ).join("");
  el("scenarioGrid").innerHTML = scenarios.map(([name, icon]) =>
    `<button class="option-card scenario-card" data-scenario="${name}"><span class="icon">${icon}</span><span>${name}</span></button>`
  ).join("");
}

function updateBeginButton() {
  el("beginButton").disabled = !(selectedLanguage && selectedScenario);
}

el("languageGrid").addEventListener("click", event => {
  const card = event.target.closest("[data-language]");
  if (!card) return;
  document.querySelectorAll("[data-language]").forEach(item => {
    item.classList.remove("selected");
    item.setAttribute("aria-pressed", "false");
  });
  card.classList.add("selected");
  card.setAttribute("aria-pressed", "true");
  selectedLanguage = card.dataset.language;
  el("scenarioSection").classList.remove("hidden");
  updateBeginButton();
});

el("scenarioGrid").addEventListener("click", event => {
  const card = event.target.closest("[data-scenario]");
  if (!card) return;
  document.querySelectorAll("[data-scenario]").forEach(item => {
    item.classList.remove("selected");
    item.setAttribute("aria-pressed", "false");
  });
  card.classList.add("selected");
  card.setAttribute("aria-pressed", "true");
  selectedScenario = card.dataset.scenario;
  updateBeginButton();
});

function addMessage(role, text) {
  const transcript = el("transcript");
  const message = document.createElement("div");
  message.className = `message ${role === "Nancy" ? "nancy" : "learner"}`;
  message.textContent = text;
  transcript.appendChild(message);
  transcript.scrollTop = transcript.scrollHeight;
}

async function playStreamingAudio(response) {
  const canStream = window.MediaSource &&
    MediaSource.isTypeSupported("audio/mpeg") &&
    response.body;
  if (!canStream) {
    setupAudioPlayer(URL.createObjectURL(await response.blob()));
    await startAudioPlayback();
    return;
  }

  const mediaSource = new MediaSource();
  const objectUrl = URL.createObjectURL(mediaSource);
  setupAudioPlayer(objectUrl);

  await new Promise((resolve, reject) => {
    mediaSource.addEventListener("sourceopen", async () => {
      try {
        const sourceBuffer = mediaSource.addSourceBuffer("audio/mpeg");
        const reader = response.body.getReader();
        let playbackStarted = false;

        while (true) {
          const {done, value} = await reader.read();
          if (done) break;
          if (!value?.byteLength) continue;

          await new Promise((resolveAppend, rejectAppend) => {
            const onUpdateEnd = () => {
              sourceBuffer.removeEventListener("error", onAppendError);
              resolveAppend();
            };
            const onAppendError = () => {
              sourceBuffer.removeEventListener("updateend", onUpdateEnd);
              rejectAppend(new Error("Murf audio stream could not be decoded."));
            };
            sourceBuffer.addEventListener("updateend", onUpdateEnd, {once:true});
            sourceBuffer.addEventListener("error", onAppendError, {once:true});
            sourceBuffer.appendBuffer(value);
          });

          if (!playbackStarted) {
            await startAudioPlayback();
            playbackStarted = true;
          }
        }

        if (!playbackStarted) throw new Error("Murf returned an empty audio stream.");
        if (mediaSource.readyState === "open") mediaSource.endOfStream();
        resolve();
      } catch (error) {
        reject(error);
      }
    }, {once:true});
  });
}

function setupAudioPlayer(objectUrl) {
  currentAudio = el("nancyAudio");
  currentAudio.onplaying = null;
  currentAudio.onpause = null;
  currentAudio.onended = null;
  currentAudio.onerror = null;
  currentAudio.pause();
  currentAudio.removeAttribute("src");
  currentAudio.load();
  if (audioObjectUrl) URL.revokeObjectURL(audioObjectUrl);
  audioObjectUrl = objectUrl;
  currentAudio.volume = 1;
  currentAudio.muted = false;
  currentAudio.src = objectUrl;
  currentAudio.onplaying = () => {
    el("speakingIndicator").classList.remove("hidden");
    el("speakingIndicator").classList.add("flex");
  };
  currentAudio.onpause = stopSpeaking;
  currentAudio.onended = stopSpeaking;
  currentAudio.onerror = () => {
    stopSpeaking();
    showToast("Nancy's audio could not be played. Try the audio player's Play button.");
  };
  currentAudio.classList.remove("hidden");
  el("audioHelp").classList.remove("hidden");
  currentAudio.load();
}

async function startAudioPlayback() {
  try {
    await currentAudio.play();
    return true;
  } catch (error) {
    stopSpeaking();
    if (error.name === "NotAllowedError") {
      showToast("Autoplay was blocked. Press Play in the audio player to hear Nancy.");
      return false;
    }
    throw error;
  }
}

function stopSpeaking() {
  el("speakingIndicator").classList.remove("flex");
  el("speakingIndicator").classList.add("hidden");
}

async function apiError(response) {
  let data;
  try { data = await response.json(); } catch (_) { data = null; }
  return data?.error || `Request failed (${response.status})`;
}

el("beginButton").addEventListener("click", async () => {
  setLoading("Nancy is preparing your conversation...", true);
  try {
    const response = await fetch(`${API}/start-session`, {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({language:selectedLanguage, scenario:selectedScenario})
    });
    if (!response.ok) throw new Error(await apiError(response));

    sessionId = response.headers.get("X-Session-ID");
    el("welcome").classList.add("hidden");
    el("conversation").classList.remove("hidden");
    el("progressBadge").classList.remove("hidden");
    el("conversationMeta").textContent = `${selectedLanguage} · ${selectedScenario}`;
    setLoading("", false);

    addMessage("Nancy", headerText(response, "X-Nancy-Text") || "Nancy is speaking...");
    await playStreamingAudio(response);
  } catch (error) {
    setLoading("", false);
    stopSpeaking();
    showToast(error.message);
  }
});

el("startRecording").addEventListener("click", async () => {
  if (!navigator.mediaDevices?.getUserMedia) {
    showToast("Microphone recording is not supported by this browser.");
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio:true});
    const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus" : "audio/webm";
    mediaRecorder = new MediaRecorder(stream, {mimeType});
    audioChunks = [];
    recordedBlob = null;
    mediaRecorder.ondataavailable = event => {
      if (event.data.size) audioChunks.push(event.data);
    };
    mediaRecorder.onstop = () => {
      recordedBlob = new Blob(audioChunks, {type:mimeType});
      el("submitResponse").disabled = !recordedBlob.size;
      el("recordStatus").textContent = "Recording ready";
      stream.getTracks().forEach(track => track.stop());
    };
    mediaRecorder.start();
    el("startRecording").disabled = true;
    el("stopRecording").disabled = false;
    el("submitResponse").disabled = true;
    el("recordButton").classList.add("recording");
    el("recordStatus").textContent = "Recording...";
  } catch (error) {
    showToast("Microphone permission was denied or is unavailable.");
  }
});

el("stopRecording").addEventListener("click", () => {
  if (mediaRecorder?.state === "recording") mediaRecorder.stop();
  el("startRecording").disabled = false;
  el("stopRecording").disabled = true;
  el("recordButton").classList.remove("recording");
});

el("submitResponse").addEventListener("click", async () => {
  if (!recordedBlob) return;
  setLoading("Transcribing and asking Nancy...", true);
  el("submitResponse").disabled = true;
  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("audio", recordedBlob, "response.webm");
  try {
    const response = await fetch(`${API}/submit-response`, {method:"POST", body:form});
    if (!response.ok) throw new Error(await apiError(response));
    const exchange = Number(response.headers.get("X-Exchange-Number") || "0");
    const complete = response.headers.get("X-Session-Complete") === "true";
    const learnerText = headerText(response, "X-Learner-Text");
    const nancyText = headerText(response, "X-Nancy-Text");
    if (learnerText) addMessage("Learner", learnerText);
    el("headerProgress").textContent = exchange;
    el("exchangeLabel").textContent = `Exchange ${exchange}/${EXCHANGE_LIMIT}`;
    el("progressFill").style.width = `${(exchange / EXCHANGE_LIMIT) * 100}%`;
    recordedBlob = null;
    el("recordStatus").textContent = "Press Start Recording for your next response";
    setLoading("", false);
    addMessage("Nancy", nancyText || "Nancy is responding...");
    await playStreamingAudio(response);
    if (complete) {
      setTimeout(loadFeedback, 700);
    }
  } catch (error) {
    setLoading("", false);
    stopSpeaking();
    showToast(error.message);
  }
});

async function loadFeedback() {
  setLoading("Nancy is preparing your feedback...", true);
  try {
    const response = await fetch(`${API}/get-feedback`, {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({session_id:sessionId})
    });
    if (!response.ok) throw new Error(await apiError(response));
    const data = await response.json();
    renderFeedback(data);
  } catch (error) {
    showToast(error.message);
  } finally {
    setLoading("", false);
  }
}

function renderFeedback(data) {
  el("conversation").classList.add("hidden");
  el("progressBadge").classList.add("hidden");
  el("feedback").classList.remove("hidden");
  const mistakes = data.grammar_mistakes?.length
    ? data.grammar_mistakes.map(item =>
      `<tr><td class="border-t px-3 py-3">${item.said || "—"}</td><td class="border-t px-3 py-3">${item.correct || "—"}</td><td class="border-t px-3 py-3">${item.rule || "—"}</td></tr>`
    ).join("")
    : `<tr><td colspan="3" class="border-t px-3 py-5 text-center text-slate-500">No learner mistakes were identified.</td></tr>`;
  const words = data.new_words?.length
    ? data.new_words.map(item => `<div class="feedback-card"><strong class="text-indigo-700">${item.word}</strong><span class="ml-2 text-slate-500">${item.meaning}</span></div>`).join("")
    : `<p class="text-slate-500">No new vocabulary was added.</p>`;

  el("feedbackContent").innerHTML = `
    <div class="grid gap-4 md:grid-cols-3">
      <div class="feedback-card flex flex-col items-center"><div class="score-ring" style="--score:${data.fluency_score}"><strong>${data.fluency_score}</strong></div><p class="mt-3 font-extrabold">Fluency Score</p></div>
      <div class="feedback-card flex flex-col items-center"><div class="score-ring" style="--score:${data.grammar_accuracy}"><strong>${data.grammar_accuracy}</strong></div><p class="mt-3 font-extrabold">Grammar Accuracy</p></div>
      <div class="feedback-card flex flex-col items-center justify-center"><span class="rounded-full bg-violet-100 px-5 py-2 text-xl font-black capitalize text-violet-700">${data.vocabulary_range}</span><p class="mt-4 font-extrabold">Vocabulary Range</p></div>
    </div>
    <div class="mt-6 feedback-card overflow-x-auto">
      <h3 class="mb-3 text-xl font-extrabold">Grammar Mistakes</h3>
      <table class="w-full min-w-[620px] text-left"><thead><tr class="text-sm text-slate-500"><th class="px-3 py-2">What You Said</th><th class="px-3 py-2">Correct Sentence</th><th class="px-3 py-2">Grammar Rule</th></tr></thead><tbody>${mistakes}</tbody></table>
    </div>
    <div class="mt-6 feedback-card"><h3 class="mb-3 text-xl font-extrabold">New Vocabulary</h3><div class="grid gap-3 sm:grid-cols-2">${words}</div></div>
    <div class="mt-6 feedback-card"><h3 class="mb-2 text-xl font-extrabold">Conversation Improvement Tip</h3><p class="text-slate-600">${data.conversation_tip}</p></div>
  `;
  document.querySelectorAll(".score-ring").forEach(ring => {
    const score = ring.style.getPropertyValue("--score");
    ring.animate([{ "--score": 0 }, { "--score": score }], {duration:900, easing:"ease-out", fill:"forwards"});
  });
}

el("endEarlyButton").addEventListener("click", () => {
  if (!confirm("End this session early? Your current progress will be lost.")) return;
  fetch(`${API}/end-session`, {
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify({session_id:sessionId})
  }).finally(resetSelection);
});

function resetSelection() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio.removeAttribute("src");
    currentAudio.load();
    currentAudio = null;
  }
  if (audioObjectUrl) {
    URL.revokeObjectURL(audioObjectUrl);
    audioObjectUrl = null;
  }
  el("nancyAudio").classList.add("hidden");
  el("audioHelp").classList.add("hidden");
  sessionId = null; selectedLanguage = null; selectedScenario = null; recordedBlob = null;
  document.querySelectorAll(".option-card").forEach(card => card.classList.remove("selected"));
  el("feedback").classList.add("hidden");
  el("conversation").classList.add("hidden");
  el("welcome").classList.remove("hidden");
  el("scenarioSection").classList.add("hidden");
  el("progressBadge").classList.add("hidden");
  el("progressFill").style.width = "0";
  el("headerProgress").textContent = "0";
  el("exchangeLabel").textContent = `Exchange 0/${EXCHANGE_LIMIT}`;
  el("transcript").innerHTML = "";
  el("feedbackContent").innerHTML = "";
  el("beginButton").disabled = true;
  el("submitResponse").disabled = true;
}

el("newSession").addEventListener("click", resetSelection);
el("recordButton").addEventListener("click", () => {
  if (mediaRecorder?.state === "recording") el("stopRecording").click();
  else el("startRecording").click();
});

renderOptions();
