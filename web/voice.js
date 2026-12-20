export function setupVoice(form, groq) {
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  const status = document.getElementById("speech");
  const summary = form.querySelector("summary");
  const format =
    groq &&
    navigator.mediaDevices?.getUserMedia &&
    window.MediaRecorder &&
    ["audio/webm", "audio/mp4", "audio/ogg"].find((type) =>
      MediaRecorder.isTypeSupported(type),
    );
  if (format)
    document.querySelector("#voice p").textContent =
      "Groq transcribes up to 30 seconds of audio. Close this section to discard before upload.";
  if ((!format && !Speech) || !window.isSecureContext) {
    summary.textContent = "Type your request";
    status.textContent =
      "Voice unavailable here. Try Chrome on HTTPS or localhost.";
    return;
  }
  const { mic, phrase, language, hint } = form.elements;
  const submit = form.querySelector('[type="submit"]');
  let active;
  function finish(message = "") {
    const session = active;
    active = null;
    mic.textContent = "Speak";
    language.disabled = phrase.readOnly = submit.disabled = false;
    if (session) hint.disabled = false;
    status.textContent = message;
    session?.abort();
  }
  document.getElementById("voice").hidden = false;
  function applyText(text) {
    if (!text) return finish("No speech detected.");
    if (text.length > phrase.maxLength) return finish("Try a shorter request.");
    phrase.value = text;
    form.elements.consent.checked = false;
    finish("Check the text, then tap Suggest details.");
  }
  async function record() {
    let stream, recorder, timer;
    const controller = new AbortController();
    const release = () => stream?.getTracks().forEach((track) => track.stop());
    const session = {
      abort() {
        clearTimeout(timer);
        controller.abort();
        release();
      },
    };
    active = session;
    status.textContent = "Waiting for microphone access…";
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (active !== session) return release();
      recorder = new MediaRecorder(stream, { mimeType: format });
      const chunks = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onerror = () => {
        if (active === session)
          finish("Recording failed. Check your microphone.");
      };
      recorder.onstop = async () => {
        release();
        if (active !== session) return;
        clearTimeout(timer);
        session.stop = null;
        mic.textContent = "Cancel";
        status.textContent = "Transcribing…";
        timer = setTimeout(
          () => finish("Transcription timed out. Try again."),
          25000,
        );
        try {
          const response = await fetch(
            "/api/transcribe?language=" + language.value.slice(0, 2),
            {
              method: "POST",
              body: new Blob(chunks, { type: format }),
              signal: controller.signal,
            },
          );
          const data = await response.json();
          if (active !== session) return;
          if (!response.ok) return finish(data.detail);
          applyText(data.text);
        } catch {
          if (active === session)
            finish(
              "Cannot reach transcription service. Check your connection.",
            );
        }
      };
      recorder.start();
      session.stop = () => {
        if (recorder.state === "recording") recorder.stop();
      };
      timer = setTimeout(session.stop, 30000);
      mic.textContent = "Stop";
      status.textContent = "Recording… Tap Stop when finished.";
    } catch (error) {
      if (active === session)
        finish(
          error.name === "NotAllowedError"
            ? "Allow microphone access in your browser settings."
            : "Cannot open microphone. Check your input device.",
        );
    }
  }
  mic.onclick = () => {
    if (active) return active.stop ? active.stop() : finish();
    if (hint.disabled) return;
    const retry =
      "Speech service ended without a transcript. Try another browser or type below.";
    document.getElementById("feedback").textContent = "";
    language.disabled =
      phrase.readOnly =
      submit.disabled =
      hint.disabled =
        true;
    mic.textContent = "Cancel";
    if (format) return record();
    try {
      const session = new Speech();
      active = session;
      session.lang = language.value;
      session.onresult = (event) => {
        if (session !== active) return;
        const text = event.results[0][0].transcript.trim();
        applyText(text);
      };
      session.onerror = ({ error }) => {
        if (session !== active) return;
        if (error === "network")
          return finish(
            "Browser speech service unreachable. Check your network or use Groq voice.",
          );
        if (error === "audio-capture")
          return finish("Microphone unavailable. Check your input device.");
        if (error === "no-speech")
          return finish("No speech detected. Try again.");
        finish(
          error === "not-allowed" || error === "service-not-allowed"
            ? "Microphone permission unavailable. Type below or allow access."
            : "Speech recognition failed (" + error + ").",
        );
      };
      session.onend = () => {
        if (session === active) finish(retry);
      };
      status.textContent = "Listening…";
      session.start();
    } catch {
      hint.disabled = false;
      finish("Voice unavailable. Type your request below.");
    }
  };
  summary.parentElement.addEventListener("toggle", () => {
    if (!summary.parentElement.open && active) finish();
  });
  form.addEventListener("reset", () => finish());
  window.addEventListener("pagehide", () => {
    if (active) finish();
  });
}
