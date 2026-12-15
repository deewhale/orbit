const { chromium } = require("./work/node_modules/playwright-core"),
  fs = require("fs");
const dir = process.argv[2] + "/",
  b = JSON.parse(fs.readFileSync(dir + "input.json", "utf8"));
const e = (x) =>
  String(x)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
const colors = {
  peach: ["#ffb38d", "#411e25", "#fff2e0"],
  ink: ["#bcb3ff", "#211947", "#f0ebff"],
  lime: ["#d5fa58", "#153b30", "#fcffe8"],
  sky: ["#80caff", "#102a57", "#ecf6ff"],
};
const [bright, ink, paper] = colors[b.palette] || colors.ink;
const base = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${e(b.brand)}</title><style>*{box-sizing:border-box}body{margin:0;color:${ink};background:${paper};font:18px/1.5 "Helvetica Neue",Arial,sans-serif;overflow-wrap:anywhere}a{color:inherit}h1,h2,p{margin:0 0 20px}h1{line-height:1.01;letter-spacing:-.054em;text-wrap:balance}summary{cursor:pointer;font-weight:bold}details{padding:18px 0;border-bottom:1px solid #0002}details p{margin:15px 0 0}.btn{display:inline-block;padding:15px 24px;border-radius:50px;color:${paper};background:${ink};text-decoration:none;font-weight:600}.box{max-width:1240px;margin:auto;padding:32px 6%}.pair{display:grid;grid-template-columns:1fr 1fr;gap:32px;align-items:center}img,video{width:100%;display:block;border-radius:18px}.small{font-size:14px}section{padding:40px 0}header{font-weight:700;font-size:25px;letter-spacing:-1px;padding-bottom:22px;border-bottom:1px solid #0003}h1{font-size:clamp(42px,5vw,82px)}@media(max-width:720px){.pair{grid-template-columns:1fr}section{padding:26px 0}}</style>`;
function creative(a, n, k) {
  const title = [a.hook, a.proof[0]?.[0], a.cta][k],
    line = [a.line, a.proof[0]?.[1], a.line][k];
  const bg = n ? ink : bright,
    fg = n ? paper : ink;
  const art = b.photo
    ? '<img id="pack" src="' + b.photo + '">'
    : a.example?.length === 4
      ? `<div class="example" style="width:830px;background:${paper};color:${ink};padding:44px 52px;border:4px solid;border-radius:24px;box-shadow:12px 16px 0 ${ink};transform:rotate(-3deg)"><div style="font-weight:700;font-size:46px;line-height:1.12;border-bottom:2px solid;padding-bottom:24px">${e(a.example[0])}</div>${a.example
          .slice(1)
          .map(
            (s, i) =>
              `<div style="font-size:34px;font-weight:550;line-height:1.2;margin:28px 0 14px"><small style="font:24px monospace">0${i + 1}　</small>${e(s)}</div><div style="height:46px;border:2px solid #20324044;border-radius:8px;background:white"></div>`,
          )
          .join("")}</div>`
      : !a.proof.length
        ? `<div class="type" style="text-align:center;max-width:860px;font:700 128px/1 Georgia;background:${paper};color:${ink};padding:56px;transform:rotate(-6deg)">${e(b.product)}</div>`
        : `<div class="cards">${a.proof.map(([title], i) => `<div><small>0${i + 1}</small>${e(title)}<span>↗</span></div>`).join("")}</div>`;
  return (
    base +
    `<style>body{height:1350px;width:1080px;overflow:hidden;background:${bg};color:${fg};position:relative}header,footer{position:absolute;left:72px;right:72px;display:flex;align-items:center;justify-content:space-between;gap:26px}header{top:48px;border-color:currentColor;font-size:36px}header small{font-size:20px;letter-spacing:.02em;text-align:right;max-width:600px;font-weight:500}h1{position:absolute;left:62px;top:155px;font-size:126px;width:950px;line-height:.96;${n ? "font-family:Georgia;font-weight:400;font-style:italic;color:" + bright : ""}}
 .art{display:grid;place-items:center;position:absolute;inset:427px 0 220px}.art>*{position:absolute}.art i{width:970px;height:365px;border-radius:100%;border:2px solid ${fg};opacity:.45}#pack{height:755px;width:940px;object-fit:contain;filter:drop-shadow(10px 28px 20px #1112);transform:rotate(${n ? -8 : 0}deg)}
 .cards{width:745px;transform:rotate(${n ? 6 : -7}deg);display:grid;gap:24px}.cards div{display:flex;align-items:center;gap:22px;letter-spacing:-2px;font-size:50px;font-weight:600;line-height:1.05;padding:34px 35px;border-radius:18px;background:${paper};color:${ink};border:3px solid;box-shadow:0 10px ${ink}}
 .cards small{font:24px monospace}.cards span{margin-left:auto}.cards div:nth-child(2){background:${bright};transform:translateX(58px)}
 footer{bottom:54px;border-top:2px solid;padding-top:30px;min-height:147px}footer p{font-size:34px;line-height:1.14;letter-spacing:-.7px;margin:0;max-width:640px}footer b{font-size:24px;line-height:1.15;max-width:335px;border-radius:55px;background:${fg};color:${bg};padding:24px 32px;text-align:center}</style>
 <header>${e(b.brand)}<small>${e(b.product)}</small></header><h1>${e(title)}</h1><div class="art">${Array.from({ length: 17 }, (_, i) => '<i style="transform:rotate(' + (i * 5 - 46) + 'deg)"></i>').join("")}${art}</div><footer><p>${e(line)}</p><b>${e(a.cta)} ↗</b></footer>`
  );
}
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const page = await browser.newPage({
      viewport: { width: 1080, height: 1350 },
    });
    for (const [i, g] of b.groups.entries()) {
      const a = {
        example: g.example,
        hook: g.headlines[0],
        line: g.line,
        cta: g.cta,
        proof: g.headlines.slice(1, 4).map((t) => [t]),
      };
      const draw = async () => {
        await page.setContent(creative(a, i % 2, 0));
        if (
          await page.evaluate(
            () => document.querySelector(".example")?.offsetHeight > 640,
          )
        ) {
          a.example = null;
          await page.setContent(creative(a, i % 2, 0));
        }
        await page.evaluate(async () => {
          for (const m of document.images) await m.decode();
          for (const [sel, h] of [
            ["h1", 248],
            ["footer p", 125],
            ["footer b", 119],
            ["header", 90],
            [".cards div", 150],
            [".type", 620],
          ]) {
            for (const el of document.querySelectorAll(sel)) {
              let size = parseFloat(getComputedStyle(el).fontSize);
              while (
                (el.offsetHeight > h || el.scrollWidth > el.clientWidth + 2) &&
                size > 16
              )
                el.style.fontSize = --size + "px";
              if (el.offsetHeight > h) throw Error("Layout overflow");
            }
          }
        });
      };
      try {
        await draw();
      } catch (err) {
        if (!b.photo) throw err;
        b.photo = "";
        await draw();
      }
      await page.screenshot({ path: dir + g.image });
      const cta =
        '<a class="btn" rel="noreferrer" href="' +
        e(g.url) +
        '">' +
        e(g.cta) +
        " ↗</a>";
      const html =
        base +
        '<div class="box"><header>' +
        e(b.brand) +
        '</header><section class="pair"><div><p>' +
        e(b.product) +
        "</p><h1>" +
        e(a.hook) +
        "</h1><p>" +
        e(g.descriptions[0]) +
        "</p>" +
        cta +
        '</div><img src="' +
        e(g.image) +
        '" alt="' +
        e(b.product) +
        '"></section>' +
        g.descriptions
          .slice(1)
          .map(
            (t, n) =>
              '<section style="border-top:1px solid #0003"><h2>' +
              e(g.headlines[n + 1]) +
              "</h2><p>" +
              e(t) +
              "</p></section>",
          )
          .join("") +
        (g.descriptions.length > 1 ? cta : "") +
        "</div>";
      fs.writeFileSync(dir + g.image.replace(".png", ".html"), html);
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
