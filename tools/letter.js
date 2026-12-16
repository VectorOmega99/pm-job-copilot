// Cover letter builder, same look as the CV: node letter.js spec.json out.docx
// spec: {name, headline, contact, linkedin, date, to:[lines], subject, salutation, paras:[...], signoff, signature:[lines], title}
const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, AlignmentType, BorderStyle, ExternalHyperlink } = require("docx");
const spec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const FONT = "Calibri", BODY = 22; // 11 pt
const R = (text, o = {}) => new TextRun({ text, font: FONT, size: BODY, ...o });
const P = (children, o = {}) => new Paragraph({ spacing: { after: 160, line: 276 }, children, ...o });
const c = [];
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [R(spec.name, { bold: true, size: 32 })] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 20 }, children: [R(spec.headline)] }));
c.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "999999", space: 6 } },
  children: [R(spec.contact + " | ", { size: 20 }), new ExternalHyperlink({ link: spec.linkedin, children: [R(spec.linkedin.replace("https://www.", ""), { size: 20 })] })] }));
c.push(P([R(spec.date)]));
c.push(new Paragraph({ spacing: { after: 160 }, children: spec.to.flatMap((l, i) => i ? [R(l, { break: 1 })] : [R(l)]) }));
c.push(P([R(spec.subject, { bold: true })]));
c.push(P([R(spec.salutation)]));
spec.paras.forEach(t => c.push(P([R(t)], { alignment: AlignmentType.JUSTIFIED })));
c.push(new Paragraph({ spacing: { after: 0 }, children: [R(spec.signoff)] }));
c.push(new Paragraph({ spacing: { before: 120 }, children: spec.signature.flatMap((l, i) => i ? [R(l, { break: 1 })] : [R(l, { bold: true })]) }));
const doc = new Document({ creator: spec.name, title: spec.title,
  styles: { default: { document: { run: { font: FONT, size: BODY } } } },
  sections: [{ properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 } } }, children: c }] });
Packer.toBuffer(doc).then(b => fs.writeFileSync(process.argv[3], b));
