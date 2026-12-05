// Scanner de QR code : API native BarcodeDetector, aucune bibliothèque tierce.
(function () {
  "use strict";
  const status = document.getElementById("scan-status");
  const video = document.getElementById("cam");
  if (!status || !video) return;

  if (!("BarcodeDetector" in window)) {
    document.getElementById("scan-native").classList.add("hidden");
    document.getElementById("scan-fallback").classList.remove("hidden");
    return;
  }
  const detector = new window.BarcodeDetector({ formats: ["qr_code"] });

  // N'accepte que les liens internes de boutique : jamais de redirection vers un site externe.
  function go(text) {
    try {
      const url = new URL(text, location.origin);
      const match = url.pathname.match(/^\/(?:b|boutique)\/([a-z0-9-]{1,80})\/?$/);
      if (url.origin === location.origin && match) {
        status.textContent = "Boutique trouvée, redirection…";
        location.assign("/boutique/" + match[1]);
        return true;
      }
      status.textContent = "Ce QR code ne correspond pas à une boutique Y-Shops.";
    } catch (e) {
      status.textContent = "QR code non reconnu.";
    }
    return false;
  }

  async function read(source) {
    const codes = await detector.detect(source);
    return codes.length ? codes[0].rawValue : null;
  }

  document.getElementById("qr-file").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      const bitmap = await createImageBitmap(file);
      const value = await read(bitmap);
      if (!value || !go(value)) { if (!value) status.textContent = "Aucun QR code détecté sur cette image."; }
    } catch (err) {
      status.textContent = "Image illisible.";
    }
  });

  document.getElementById("start-cam").addEventListener("click", async () => {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    } catch (e) {
      status.textContent = "Caméra indisponible : chargez plutôt une image du QR code.";
      return;
    }
    video.srcObject = stream;
    video.classList.remove("hidden");
    await video.play();
    status.textContent = "Visez le QR code…";
    const stop = () => stream.getTracks().forEach((t) => t.stop());
    const loop = async () => {
      if (video.readyState >= video.HAVE_ENOUGH_DATA) {
        try {
          const value = await read(video);
          if (value && go(value)) { stop(); return; }
        } catch (e) { /* image suivante */ }
      }
      setTimeout(loop, 250);
    };
    loop();
  });
})();
