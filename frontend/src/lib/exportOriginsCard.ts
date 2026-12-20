import type { AncientOriginsResult, G25Match } from "@/lib/api";

export interface OriginsCardData {
  profileLabel?: string | null;
  isSimulatedK36?: boolean;
  ancientOrigins: AncientOriginsResult | null;
  matches: G25Match[];
}

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number
) {
  const radius = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.arcTo(x + w, y, x + w, y + h, radius);
  ctx.arcTo(x + w, y + h, x, y + h, radius);
  ctx.arcTo(x, y + h, x, y, radius);
  ctx.arcTo(x, y, x + w, y, radius);
  ctx.closePath();
}

function truncateText(
  ctx: CanvasRenderingContext2D,
  text: string,
  maxWidth: number
): string {
  if (ctx.measureText(text).width <= maxWidth) return text;
  let out = text;
  while (out.length > 3 && ctx.measureText(`${out}…`).width > maxWidth) {
    out = out.slice(0, -1);
  }
  return `${out}…`;
}

function drawPill(
  ctx: CanvasRenderingContext2D,
  text: string,
  rightX: number,
  y: number,
  bgColor: string,
  borderColor: string,
  textColor: string
): number {
  ctx.font = '600 13px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
  const tw = ctx.measureText(text).width;
  const padX = 14;
  const h = 28;
  const w = tw + padX * 2;
  const x = rightX - w;

  drawRoundedRect(ctx, x, y, w, h, 14);
  ctx.fillStyle = bgColor;
  ctx.fill();
  ctx.strokeStyle = borderColor;
  ctx.lineWidth = 1;
  ctx.stroke();

  ctx.fillStyle = textColor;
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";
  ctx.fillText(text, x + padX, y + h / 2 + 0.5);
  return x;
}

export function exportOriginsCardPng(data: OriginsCardData): void {
  const W = 1200;
  const H = 675;

  const canvas = document.createElement("canvas");
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  // 1. Background (#0b1120) with subtle atmospheric radial glow
  ctx.fillStyle = "#0b1120";
  ctx.fillRect(0, 0, W, H);

  const glow1 = ctx.createRadialGradient(220, 90, 20, 220, 90, 520);
  glow1.addColorStop(0, "rgba(45, 212, 191, 0.12)");
  glow1.addColorStop(1, "rgba(11, 17, 32, 0)");
  ctx.fillStyle = glow1;
  ctx.fillRect(0, 0, W, H);

  const glow2 = ctx.createRadialGradient(980, 580, 20, 980, 580, 480);
  glow2.addColorStop(0, "rgba(216, 181, 108, 0.10)");
  glow2.addColorStop(1, "rgba(11, 17, 32, 0)");
  ctx.fillStyle = glow2;
  ctx.fillRect(0, 0, W, H);

  // Subtle outer frame border
  drawRoundedRect(ctx, 20, 20, W - 40, H - 40, 22);
  ctx.strokeStyle = "rgba(255, 255, 255, 0.10)";
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // 2. Header
  const padX = 52;
  const headerY = 50;

  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.font = '700 34px Georgia, "Times New Roman", serif';
  ctx.fillStyle = "#f7f2e7";
  ctx.fillText("KLADIA", padX, headerY);

  ctx.font = '500 12px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
  ctx.fillStyle = "#5eead4";
  ctx.fillText("DEEP ORIGINS & LINEAGE", padX, headerY + 42);

  // Right-side Header Badges: Fit Distance + Simulated/Official G25
  let cursorRight = W - padX;
  if (data.ancientOrigins) {
    const fit = data.ancientOrigins.fit_distance;
    const fitLabel = fit < 0.025 ? "Excellent" : fit <= 0.045 ? "Good" : "Moderate";
    const fitBg =
      fit < 0.025
        ? "rgba(16, 185, 129, 0.16)"
        : fit <= 0.045
        ? "rgba(245, 158, 11, 0.16)"
        : "rgba(244, 63, 94, 0.16)";
    const fitBorder =
      fit < 0.025
        ? "rgba(52, 211, 153, 0.45)"
        : fit <= 0.045
        ? "rgba(251, 191, 36, 0.45)"
        : "rgba(251, 113, 133, 0.45)";
    const fitText =
      fit < 0.025 ? "#a7f3d0" : fit <= 0.045 ? "#fde68a" : "#fecdd3";

    cursorRight =
      drawPill(
        ctx,
        `Fit ${fit.toFixed(4)} · ${fitLabel}`,
        cursorRight,
        headerY + 10,
        fitBg,
        fitBorder,
        fitText
      ) - 10;
  }

  const badgeText = data.isSimulatedK36
    ? "Simulated G25 (K36)"
    : "Official G25";
  drawPill(
    ctx,
    badgeText,
    cursorRight,
    headerY + 10,
    data.isSimulatedK36
      ? "rgba(232, 121, 249, 0.18)"
      : "rgba(56, 189, 248, 0.16)",
    data.isSimulatedK36
      ? "rgba(232, 121, 249, 0.45)"
      : "rgba(56, 189, 248, 0.45)",
    data.isSimulatedK36 ? "#fae8ff" : "#bae6fd"
  );

  // Header divider line
  ctx.strokeStyle = "rgba(255, 255, 255, 0.10)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(padX, 118);
  ctx.lineTo(W - padX, 118);
  ctx.stroke();

  // 3. Two-Column Body Panels
  const colY = 140;
  const colH = 466;
  const gap = 28;
  const leftW = 554;
  const rightW = W - padX * 2 - leftW - gap;
  const leftX = padX;
  const rightX = leftX + leftW + gap;

  // Left Panel: Hunter-Gatherer & Farmer Breakdown
  drawRoundedRect(ctx, leftX, colY, leftW, colH, 16);
  ctx.fillStyle = "rgba(255, 255, 255, 0.03)";
  ctx.fill();
  ctx.strokeStyle = "rgba(216, 181, 108, 0.28)";
  ctx.lineWidth = 1;
  ctx.stroke();

  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.font = '600 12px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
  ctx.fillStyle = "#f2d699";
  ctx.fillText("HUNTER-GATHERER & FARMER BREAKDOWN", leftX + 24, colY + 22);

  const components = (data.ancientOrigins?.components ?? []).slice(0, 8);
  if (components.length === 0) {
    ctx.font = '400 14px Inter, system-ui, sans-serif';
    ctx.fillStyle = "#94a3b8";
    ctx.fillText("No ancient admixture components available.", leftX + 24, colY + 64);
  } else {
    // Stacked proportional bar
    const stackX = leftX + 24;
    const stackY = colY + 48;
    const stackW = leftW - 48;
    const stackH = 12;

    ctx.save();
    drawRoundedRect(ctx, stackX, stackY, stackW, stackH, 6);
    ctx.clip();
    let curX = stackX;
    for (const comp of data.ancientOrigins?.components ?? []) {
      const segW = (comp.percentage / 100) * stackW;
      ctx.fillStyle = comp.color || "#d8b56c";
      ctx.fillRect(curX, stackY, segW + 0.5, stackH);
      curX += segW;
    }
    ctx.restore();

    // Per-component horizontal bars (up to 8)
    const rowStartY = colY + 80;
    const rowStep = 46;
    const barW = leftW - 48;

    components.forEach((comp, idx) => {
      const ry = rowStartY + idx * rowStep;
      const color = comp.color || "#d8b56c";

      // Color dot
      ctx.beginPath();
      ctx.arc(stackX + 5, ry + 8, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();

      // Name
      ctx.font = '500 14px Inter, system-ui, sans-serif';
      ctx.fillStyle = "#f5efe2";
      ctx.textAlign = "left";
      ctx.textBaseline = "top";
      ctx.fillText(truncateText(ctx, comp.name, barW - 95), stackX + 18, ry);

      // Percentage
      ctx.font = '600 14px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
      ctx.fillStyle = "#f7e6bf";
      ctx.textAlign = "right";
      ctx.fillText(`${comp.percentage.toFixed(1)}%`, stackX + barW, ry);

      // Progress track
      drawRoundedRect(ctx, stackX, ry + 23, barW, 8, 4);
      ctx.fillStyle = "rgba(255, 255, 255, 0.08)";
      ctx.fill();

      // Progress fill
      const fillW = Math.max(6, (Math.min(100, comp.percentage) / 100) * barW);
      drawRoundedRect(ctx, stackX, ry + 23, fillW, 8, 4);
      ctx.fillStyle = color;
      ctx.fill();
    });
  }

  // Right Panel: Closest Modern/Ancient Populations
  drawRoundedRect(ctx, rightX, colY, rightW, colH, 16);
  ctx.fillStyle = "rgba(255, 255, 255, 0.03)";
  ctx.fill();
  ctx.strokeStyle = "rgba(45, 212, 191, 0.25)";
  ctx.lineWidth = 1;
  ctx.stroke();

  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.font = '600 12px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
  ctx.fillStyle = "#5eead4";
  ctx.fillText("CLOSEST POPULATIONS (25D EUCLIDEAN)", rightX + 24, colY + 22);

  const topMatches = data.matches.slice(0, 6);
  if (topMatches.length === 0) {
    ctx.font = '400 14px Inter, system-ui, sans-serif';
    ctx.fillStyle = "#94a3b8";
    ctx.fillText("No closest populations loaded.", rightX + 24, colY + 64);
  } else {
    const mStartY = colY + 56;
    const mStep = 65;
    const cardW = rightW - 48;
    const maxDist = Math.max(...topMatches.map((m) => m.distance), 0.12);

    topMatches.forEach((m, idx) => {
      const my = mStartY + idx * mStep;
      const cx = rightX + 24;

      drawRoundedRect(ctx, cx, my, cardW, 55, 10);
      ctx.fillStyle = "rgba(255, 255, 255, 0.03)";
      ctx.fill();
      ctx.strokeStyle = "rgba(255, 255, 255, 0.07)";
      ctx.lineWidth = 1;
      ctx.stroke();

      // Rank
      ctx.font = '600 13px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
      ctx.fillStyle = "#e879f9";
      ctx.textAlign = "left";
      ctx.textBaseline = "top";
      ctx.fillText(`#${idx + 1}`, cx + 14, my + 11);

      // Population Name
      const cleanName = m.name.replace(/_/g, " ");
      ctx.font = '600 15px Inter, system-ui, sans-serif';
      ctx.fillStyle = "#f5efe2";
      ctx.fillText(truncateText(ctx, cleanName, cardW - 140), cx + 44, my + 10);

      // Distance
      ctx.font = '600 14px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
      ctx.fillStyle = "#f5d0fe";
      ctx.textAlign = "right";
      ctx.fillText(m.distance.toFixed(4), cx + cardW - 14, my + 11);

      // Region + Era subtitle
      ctx.font = '400 11.5px Inter, system-ui, sans-serif';
      ctx.fillStyle = "#94a3b8";
      ctx.textAlign = "left";
      const eraTag = m.era.toLowerCase() === "ancient" ? "Ancient" : "Modern";
      ctx.fillText(
        truncateText(ctx, `${eraTag} · ${m.region}`, cardW - 58),
        cx + 44,
        my + 31
      );

      // Closeness mini bar along bottom of card
      const closeness = Math.max(0.12, 1 - m.distance / (maxDist * 1.15));
      drawRoundedRect(ctx, cx + 14, my + 47, (cardW - 28) * closeness, 3, 1.5);
      ctx.fillStyle = "#2dd4bf";
      ctx.fill();
    });
  }

  // 4. Footer Watermark
  ctx.textBaseline = "middle";
  ctx.font = '500 12px "JetBrains Mono", ui-monospace, SFMono-Regular, monospace';
  ctx.fillStyle = "rgba(148, 163, 184, 0.72)";
  ctx.textAlign = "left";
  ctx.fillText("Generated locally on Kladia", padX, H - 40);

  ctx.textAlign = "right";
  ctx.fillStyle = "rgba(148, 163, 184, 0.55)";
  ctx.fillText("kladia · Eurogenes G25 & Ancient Origins", W - padX, H - 40);

  // Trigger instant PNG download
  const dataUrl = canvas.toDataURL("image/png");
  const link = document.createElement("a");
  link.href = dataUrl;
  link.download = "kladia-origins-card.png";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}
