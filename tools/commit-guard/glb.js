"use strict";

const { TextDecoder } = require("node:util");
const { fail, LIMITS } = require("./common");
const { detect } = require("./detectors");

function glbLimit(file, entry, policy) {
  if (!policy || !file.endsWith(".glb") || !policy.directories.some(dir => file.startsWith(dir + "/"))) return;
  if (entry.type !== "blob" || entry.mode !== "100644" || /[\\:\x00-\x1f\x7f]/.test(file) ||
      file.split("/").some(part => !part || /[. ]$/.test(part))) {
    fail(2, "GLB policy requires a regular, non-executable asset at a canonical path.");
  }
  return policy.maxBytes;
}

function invalid() { fail(2, "Invalid or unsupported GLB; expected self-contained glTF 2.0 with JSON and BIN chunks."); }

// Restrict the exception to an inspectable container, not arbitrary files with
// a .glb suffix. This is not a geometry, image or full glTF conformance check.
function metadata(bytes) {
  if (bytes.length < 32 || bytes.readUInt32LE(0) !== 0x46546c67 || bytes.readUInt32LE(4) !== 2 ||
      bytes.readUInt32LE(8) !== bytes.length || bytes.readUInt32LE(16) !== 0x4e4f534a) invalid();
  const jsonLength = bytes.readUInt32LE(12);
  const bin = 20 + jsonLength;
  if (!jsonLength || jsonLength % 4 || jsonLength > LIMITS.blob || bin + 8 > bytes.length ||
      bytes.readUInt32LE(bin + 4) !== 0x004e4942) invalid();
  const binLength = bytes.readUInt32LE(bin);
  if (!binLength || binLength % 4 || bin + 8 + binLength !== bytes.length) invalid();

  const json = bytes.subarray(20, bin);
  let doc, decoded, keys = 0;
  try {
    const source = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(json);
    doc = JSON.parse(source, (key, value) => {
      if (key.toLowerCase() === "uri") invalid();
      if (value && typeof value === "object" && !Array.isArray(value)) keys += Object.keys(value).length;
      return value;
    });
    // Count separators outside string literals. Duplicate keys would otherwise
    // silently discard earlier values (including whole subtrees) during parsing.
    const plain = source.replace(/"(?:[^"\\]|\\.)*"|:/g, token => {
      if (token === ":") keys--;
      return token.includes("\\") ? '"' + JSON.parse(token) + '"' : token;
    });
    if (keys !== 0 || plain.includes("\0")) invalid();
    if (plain !== source) decoded = Buffer.from(plain);
  } catch { invalid(); }
  if (doc?.asset?.version !== "2.0" || !Array.isArray(doc.buffers) || doc.buffers.length !== 1) invalid();
  const size = doc.buffers[0]?.byteLength;
  if (!Number.isSafeInteger(size) || size < 1 || size > binLength || binLength - size > 3 ||
      bytes.subarray(bin + 8 + size).some(byte => byte !== 0)) invalid();
  const { bufferViews = [], images = [] } = doc;
  if (!Array.isArray(bufferViews) || !Array.isArray(images)) invalid();
  for (const view of bufferViews) {
    if (view?.buffer !== 0) invalid();
    const { byteOffset = 0, byteLength } = view;
    if (!Number.isSafeInteger(byteOffset) || byteOffset < 0 || !Number.isSafeInteger(byteLength) ||
        byteLength < 1 || byteOffset + byteLength > size) invalid();
  }
  for (const image of images) {
    if (!Number.isSafeInteger(image?.bufferView) || image.bufferView < 0 || image.bufferView >= bufferViews.length) invalid();
  }
  return { json, decoded };
}

function detectGlb(file, entry, bytes, context) {
  const { json, decoded } = metadata(bytes);
  const findings = detect(file, entry, json, context);
  if (decoded) {
    const seen = new Set(findings.map(f => f.identity));
    for (const finding of detect(file, entry, decoded, context)) {
      if (!seen.has(finding.identity)) findings.push(finding);
    }
  }
  findings.push({ rule: "GLB_BINARY_UNSCANNED", severity: "warning", line: 1, coverage: true });
  return findings;
}

module.exports = { glbLimit, detectGlb };
