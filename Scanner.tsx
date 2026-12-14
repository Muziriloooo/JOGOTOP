import React, { useState, useEffect, useRef } from "react";
import jsQR from "jsqr";
import { Camera, Flashlight, Image, Search } from "lucide-react";
export function Reader({ scan }) {
  const video = useRef<HTMLVideoElement>(null),
    [device, D] = useState(""),
    [cams, C] = useState([]),
    [active, A] = useState(false),
    [err, E] = useState(""),
    [light, L] = useState(false);
  function read(source, w, h) {
    const c = document.createElement("canvas");
    let scale = Math.min(1, 1200 / Math.max(w, h));
    c.width = w * scale;
    c.height = h * scale;
    let ctx = c.getContext("2d");
    ctx.drawImage(source, 0, 0, c.width, c.height);
    let result = jsQR(
      ctx.getImageData(0, 0, c.width, c.height).data,
      c.width,
      c.height,
    );
    if (result) {
      A(false);
      navigator.vibrate?.(90);
      scan(result.data);
      return true;
    }
  }
  useEffect(() => {
    if (!active) return;
    let stopped = false,
      stream,
      timer;
    async function start() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: device
            ? { deviceId: { exact: device } }
            : { facingMode: { ideal: "environment" } },
        });
        if (stopped) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        video.current.srcObject = stream;
        C(
          (await navigator.mediaDevices.enumerateDevices()).filter(
            (x) => x.kind === "videoinput",
          ),
        );
        timer = setInterval(() => {
          let v = video.current;
          if (v?.videoWidth && read(v, v.videoWidth, v.videoHeight))
            clearInterval(timer);
        }, 350);
      } catch {
        E(
          "Câmera indisponível. Verifique HTTPS e permissão ou use uma imagem.",
        );
        A(false);
      }
    }
    start();
    return () => {
      stopped = true;
      clearInterval(timer);
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [active, device]);
  return (
    <section className="reader">
      <h2>Escanear equipamento</h2>
      <video hidden={!active} ref={video} playsInline autoPlay muted />
      {active && (
        <>
          <select aria-label="Câmera" onChange={(e) => D(e.target.value)}>
            <option value="">Automática</option>
            {cams.map((c) => (
              <option key={c.deviceId} value={c.deviceId}>
                {c.label}
              </option>
            ))}
          </select>
          <button
            onClick={async () => {
              let t = (
                video.current.srcObject as MediaStream
              ).getVideoTracks()[0];
              if (!(t?.getCapabilities() as any)?.torch)
                return E("Lanterna indisponível");
              await t.applyConstraints({
                advanced: [{ torch: !light } as any],
              });
              L(!light);
            }}
          >
            <Flashlight />
            Lanterna
          </button>
        </>
      )}
      <div className="row">
        <button className="primary" onClick={() => A(!active)}>
          <Camera />
          {active ? "Parar" : "Abrir câmera"}
        </button>
        <label className="btn">
          <Image />
          Galeria
          <input
            hidden
            type="file"
            accept="image/*"
            onChange={async (e) => {
              try {
                const i = await createImageBitmap(e.target.files[0]);
                if (!read(i, i.width, i.height)) E("Código não encontrado");
              } catch {
                E("Imagem inválida");
              }
            }}
          />
        </label>
      </div>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault();
          scan(e.currentTarget.codigo.value);
        }}
      >
        <input
          required
          name="codigo"
          placeholder="Código SIM, VOID, série ou QR"
        />
        <button aria-label="Buscar">
          <Search />
        </button>
      </form>
      <p role="alert">{err}</p>
    </section>
  );
}
