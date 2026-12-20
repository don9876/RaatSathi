export function setupVoice(form) {
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  const status = document.getElementById("speech");
  const summary = form.querySelector("summary");
  if (!Speech || !window.isSecureContext) {
    summary.textContent = "Type your request";
    status.textContent = "Voice unavailable here. Try Chrome on HTTPS or localhost.";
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
  mic.onclick = () => {
    if (active) return finish();
    if (hint.disabled) return;
    const retry = "Couldn’t hear you. Try again or type below.";
    try {
      const session = new Speech();
      active = session;
      session.lang = language.value;
      session.onresult = (event) => {
        if (session !== active) return;
        const text = event.results[0][0].transcript.trim();
        if (!text) return finish(retry);
        if (text.length > phrase.maxLength) return finish("Try a shorter request.");
        phrase.value = text;
        form.elements.consent.checked = false;
        finish("Check the text, then tap Suggest details.");
      };
      session.onerror = ({ error }) => {
        if (session !== active) return;
        finish(error === "not-allowed" || error === "service-not-allowed"
          ? "Microphone permission unavailable. Type below or allow access."
          : retry);
      };
      session.onend = () => {
        if (session === active) finish(retry);
      };
      document.getElementById("feedback").textContent = "";
      language.disabled = phrase.readOnly = submit.disabled = hint.disabled = true;
      mic.textContent = "Cancel";
      status.textContent = "Listening…";
      session.start();
    } catch {
      finish("Voice unavailable. Type your request below.");
    }
  };
  summary.parentElement.addEventListener("toggle", () => {
    if (!summary.parentElement.open && active) finish();
  });
  form.addEventListener("reset", () => finish());
  window.addEventListener("pagehide", () => { if (active) finish(); });
}
