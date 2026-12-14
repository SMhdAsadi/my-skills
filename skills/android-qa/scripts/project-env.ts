#!/usr/bin/env bun
import { execSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { basename, join, resolve } from 'node:path';

// One-shot Android project + emulator + Metro environment probe.
// Usage: bun project-env.ts [worktree_dir] [--serial <id>] [--emulator] [--reverse] [--port 8081]

const args = process.argv.slice(2);
let worktreeDir = process.cwd();
let requestedSerial: string | null = null;
let preferEmulator = false;
let doReverse = false;
let metroPort = 8081;

for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--reverse') doReverse = true;
  else if (a === '--emulator') preferEmulator = true;
  else if (a === '--serial' && args[i + 1]) requestedSerial = args[++i];
  else if (a === '--port' && args[i + 1]) metroPort = Number(args[++i]);
  else if (!a.startsWith('--')) worktreeDir = resolve(a);
}

function run(cmd: string, cwd = worktreeDir): string {
  try {
    return execSync(cmd, { cwd, stdio: ['ignore', 'pipe', 'pipe'] })
      .toString()
      .trim();
  } catch {
    return '';
  }
}

const branch = run('git rev-parse --abbrev-ref HEAD');
const gitRoot = run('git rev-parse --show-toplevel') || worktreeDir;
const dirName = basename(gitRoot);

// Detect project name & base Android package
let projectName = dirName;
let basePackage: string | null = null;
const pkgJsonPath = join(gitRoot, 'package.json');
if (existsSync(pkgJsonPath)) {
  try {
    const pkg = JSON.parse(readFileSync(pkgJsonPath, 'utf8'));
    if (pkg.name) projectName = pkg.name;
  } catch {
    // ignore
  }
}

const appJsonPath = join(gitRoot, 'app.json');
if (existsSync(appJsonPath)) {
  try {
    const appJson = JSON.parse(readFileSync(appJsonPath, 'utf8'));
    basePackage = appJson?.expo?.android?.package ?? null;
  } catch {
    // ignore
  }
}

// Optional branch-specific dev package detection (repos that hash the branch, e.g. ADR-driven flavors)
let branchPackage: string | null = null;
const genericDevPackage = basePackage ? `${basePackage}.dev` : null;
const appVariantsPath = join(gitRoot, 'scripts', 'appVariants.ts');
if (existsSync(appVariantsPath)) {
  try {
    const mod = await import(appVariantsPath);
    if (typeof mod.getDevBranchHash === 'function' && branch) {
      const hash = mod.getDevBranchHash(branch);
      const branchBase = process.env.QA_BASE_PACKAGE ?? basePackage;
      if (branchBase) branchPackage = `${branchBase}.dev.b${hash}`;
    }
  } catch {
    // ignore import errors on older branches
  }
}

const adbDevicesRaw = run('adb devices -l');
const devices = adbDevicesRaw
  .split('\n')
  .slice(1)
  .map((l) => l.trim())
  .filter(Boolean)
  .map((l) => {
    const parts = l.split(/\s+/);
    return { serial: parts[0], state: parts[1] };
  });

const readyDevices = devices.filter((d) => d.state === 'device');
const physicalDevices = readyDevices.filter((d) => !d.serial.startsWith('emulator-'));
const emulatorDevices = readyDevices.filter((d) => d.serial.startsWith('emulator-'));
// Prefer USB physical over wireless physical, and physical over emulator unless --emulator is passed
const preferredPhysical =
  physicalDevices.find((d) => !d.serial.includes(':')) ?? physicalDevices[0] ?? null;
const preferredEmulator = emulatorDevices[0] ?? null;

const activeSerial =
  (requestedSerial && readyDevices.find((d) => d.serial === requestedSerial)?.serial) ??
  (preferEmulator
    ? (preferredEmulator?.serial ?? preferredPhysical?.serial)
    : (preferredPhysical?.serial ?? preferredEmulator?.serial)) ??
  null;
const deviceKind = activeSerial
  ? activeSerial.startsWith('emulator-')
    ? 'emulator'
    : 'physical'
  : null;
const scrcpyRunning = run('pgrep -x scrcpy').length > 0;

let installedMatchingPackages: string[] = [];
if (activeSerial && basePackage) {
  const pkgs = run(`adb -s ${activeSerial} shell pm list packages ${basePackage}`);
  installedMatchingPackages = pkgs
    .split('\n')
    .map((l) => l.replace(/^package:/, '').trim())
    .filter(Boolean);
}

if (activeSerial && doReverse) {
  run(`adb -s ${activeSerial} reverse tcp:${metroPort} tcp:${metroPort}`);
}

// Auto-detect recommended package: prefer branch-specific dev if installed, else generic dev.
// Never silently fall back to production basePackage when dev flavors exist (protects personal prod app on physical devices).
let recommendedPackage: string | null = null;
if (branchPackage && installedMatchingPackages.includes(branchPackage)) {
  recommendedPackage = branchPackage;
} else if (genericDevPackage && installedMatchingPackages.includes(genericDevPackage)) {
  recommendedPackage = genericDevPackage;
} else if (branchPackage || genericDevPackage) {
  recommendedPackage = branchPackage ?? genericDevPackage;
} else {
  recommendedPackage = basePackage;
}

const metroPid = run(`lsof -nP -iTCP:${metroPort} -sTCP:LISTEN -t`);
const metroRunning = metroPid.length > 0;

console.log(
  JSON.stringify(
    {
      projectName,
      worktreeDir: gitRoot,
      branch,
      basePackage,
      branchPackage,
      branchPackageInstalled: branchPackage
        ? installedMatchingPackages.includes(branchPackage)
        : null,
      genericDevPackage,
      genericDevPackageInstalled: genericDevPackage
        ? installedMatchingPackages.includes(genericDevPackage)
        : null,
      recommendedPackage,
      installedMatchingPackages,
      activeSerial,
      deviceKind,
      scrcpyRunning,
      devices,
      metroPort,
      metroRunning,
      androidDirExists: existsSync(join(gitRoot, 'android')),
    },
    null,
    2,
  ),
);
