// CV builder (ATS-safe, single column, Calibri, A4): node make_cv.js spec.json out.docx
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, LevelFormat, TabStopType,
  BorderStyle, ExternalHyperlink,
} = require("docx");

const spec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const out = process.argv[3];
const FONT = "Calibri";
const BODY = 21; // 10.5 pt
const RIGHT = 9746; // A4 width minus 0.75in margins, in DXA

const R = (text, o = {}) => new TextRun({ text, font: FONT, size: BODY, ...o });
const section = (t) => new Paragraph({
  spacing: { before: 160, after: 60 }, keepNext: true,
  border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "999999", space: 2 } },
  children: [R(t.toUpperCase(), { bold: true, size: 22 })],
});
const bullet = (t) => new Paragraph({ numbering: { reference: "b", level: 0 }, spacing: { after: 30 }, children: [R(t)] });
const para = (t) => new Paragraph({ spacing: { after: 40 }, children: [R(t)] });
const line = (label, text) => new Paragraph({ spacing: { after: 30 }, children: [R(label + ": ", { bold: true }), R(text)] });
const dated = (bold, rest, date, after = 20) => new Paragraph({
  tabStops: [{ type: TabStopType.RIGHT, position: RIGHT }], spacing: { after }, keepNext: true,
  children: [R(bold, { bold: true }), R(rest), R(`\t${date}`)],
});

const c = [];
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [R(spec.name, { bold: true, size: 32 })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [R(spec.headline, { size: 22 })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, children: [
  R(spec.contact + " | "),
  new ExternalHyperlink({ link: spec.linkedin, children: [R(spec.linkedin.replace("https://www.", ""))] }),
] }));

c.push(section("Summary"));
c.push(para(spec.summary));
if (spec.competencies) {
  c.push(section("Core Competencies"));
  spec.competencies.forEach(([l, t]) => c.push(line(l, t)));
}
c.push(section("Experience"));
for (const r of spec.roles) {
  c.push(new Paragraph({ spacing: { before: 100, after: 0 }, keepNext: true }));
  c.push(dated(r.company, `, ${r.location}`, r.dates, 0));
  c.push(new Paragraph({ spacing: { after: 40 }, keepNext: true, children: [R(r.title, { italics: true })] }));
  if (r.groups) {
    for (const g of r.groups) {
      c.push(new Paragraph({ spacing: { before: 40, after: 20 }, keepNext: true, children: [R(g.label, { bold: true })] }));
      g.bullets.forEach((b) => c.push(bullet(b)));
    }
  } else r.bullets.forEach((b) => c.push(bullet(b)));
}
for (const s of spec.extra || []) {
  c.push(section(s.title));
  if (s.dated) s.dated.forEach(([b, rest, d]) => c.push(dated(b, rest, d)));
  if (s.bullets) s.bullets.forEach((b) => c.push(bullet(b)));
  if (s.lines) s.lines.forEach(([l, t]) => c.push(line(l, t)));
}

const doc = new Document({
  creator: spec.name, title: spec.title,
  styles: { default: { document: { run: { font: FONT, size: BODY } } } },
  numbering: { config: [{ reference: "b", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•",
    alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 300, hanging: 220 } } } }] }] },
  sections: [{ properties: { page: { size: { width: 11906, height: 16838 },
    margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 } } }, children: c }],
});
Packer.toBuffer(doc).then((b) => fs.writeFileSync(out, b));
