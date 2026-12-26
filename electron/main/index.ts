import { app, BrowserWindow, ipcMain, dialog, shell } from 'electron';
import * as path from 'path';
import * as fs from 'fs';
import { pathToFileURL } from 'url';
import { spawn, ChildProcess } from 'child_process';

let mainWindow: BrowserWindow | null = null;
let engineProcess: ChildProcess | null = null;
let requestId = 0;
const pending = new Map<number, { resolve: (v: any) => void; reject: (e: any) => void }>();
let buffer = '';

function getEnginePath(): string {
  if (app.isPackaged) return path.join(process.resourcesPath, 'engine', 'voterslip_engine.exe');
  return path.join(app.getAppPath(), 'python-engine', 'run_engine.py');
}

function getPythonCommand(): string {
  return process.env.VOTERSLIP_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
}

function startEngine() {
  const enginePath = getEnginePath();
  const tesseractDir = app.isPackaged
    ? path.join(process.resourcesPath, 'tesseract')
    : path.join(app.getAppPath(), 'resources', 'tesseract');
  const tessdataDir = path.join(tesseractDir, 'tessdata');
  const engineEnv = {
    ...process.env,
    PATH: fs.existsSync(tesseractDir) ? `${tesseractDir}${path.delimiter}${process.env.PATH || ''}` : (process.env.PATH || ''),
    ...(fs.existsSync(tessdataDir) ? { TESSDATA_PREFIX: tessdataDir } : {}),
  };
  if (app.isPackaged) {
    engineProcess = spawn(enginePath, [], { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true, env: engineEnv });
  } else {
    engineProcess = spawn(getPythonCommand(), [enginePath], { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true, env: engineEnv });
  }

  engineProcess.stdout?.on('data', (chunk) => {
    buffer += chunk.toString('utf8');
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';
    for (const line of lines) {
      if (!line.trim()) continue;
      try {
        const msg = JSON.parse(line);
        const cb = pending.get(msg.id);
        if (cb) {
          pending.delete(msg.id);
          if (msg.error) cb.reject(new Error(msg.error));
          else cb.resolve(msg.result);
        }
      } catch (err) {
        console.error('RPC parse error:', err, line);
      }
    }
  });

  engineProcess.stderr?.on('data', (data) => {
    console.error('[Python Engine]:', data.toString('utf8'));
  });

  engineProcess.on('error', (error) => {
    console.error('[Python Engine] failed to start:', error);
    for (const [, cb] of pending.entries()) cb.reject(error);
    pending.clear();
    engineProcess = null;
  });

  engineProcess.on('exit', () => {
    engineProcess = null;
    for (const [, cb] of pending.entries()) {
      cb.reject(new Error('Python engine restarted; please retry.'));
    }
    pending.clear();
  });
}

function callEngine(method: string, params: any = {}): Promise<any> {
  return new Promise((resolve, reject) => {
    if (!engineProcess || !engineProcess.stdin) startEngine();
    if (!engineProcess || !engineProcess.stdin) {
      return reject(new Error('Python engine is not running'));
    }
    const id = ++requestId;
    const timeout = setTimeout(() => {
      if (pending.has(id)) { pending.delete(id); reject(new Error(`Engine request timed out: ${method}`)); }
    }, 30 * 60 * 1000);
    pending.set(id, {
      resolve: (value) => { clearTimeout(timeout); resolve(value); },
      reject: (error) => { clearTimeout(timeout); reject(error); }
    });
    engineProcess.stdin.write(JSON.stringify({ id, method, params }) + '\n', 'utf8', (error) => {
      if (error && pending.has(id)) { pending.delete(id); clearTimeout(timeout); reject(error); }
    });
  });
}

function createWindow() {
  const iconPath = app.isPackaged
    ? path.join(process.resourcesPath, 'build', 'icon.ico')
    : path.join(app.getAppPath(), 'build/icon.png');
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 900,
    minHeight: 740,
    title: 'VoterSlip Pro v5.0 – Enterprise Quality Edition',
    icon: iconPath,
    backgroundColor: '#060913',
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      contextIsolation: true,
      nodeIntegration: false
    }
  });

  if (app.isPackaged) {
    mainWindow.loadFile(path.join(app.getAppPath(), 'dist/index.html'));
  } else {
    mainWindow.loadURL('http://localhost:5173');
  }
}

async function generateHtmlTemplatePdf(params: any) {
  if (!mainWindow) throw new Error('Main window is not ready');
  const job = await callEngine('prepare_html_template_job', params);
  let printWindow: BrowserWindow | null = null;
  try {
    const templatePath = app.isPackaged
      ? path.join(process.resourcesPath, 'templates', 'bangla_election_voter_slip_generator.html')
      : path.join(app.getAppPath(), 'resources', 'templates', 'bangla_election_voter_slip_generator.html');
    if (!fs.existsSync(templatePath)) throw new Error('Bundled HTML template file was not found');
    const fontSettings = await callEngine('get_settings', {});
    const selectedFontPath = String(fontSettings?.pdf_font_path || '');
    const customFontUrl = selectedFontPath && fs.existsSync(selectedFontPath) ? pathToFileURL(selectedFontPath).href : null;
    const payload = {
      candidate: {
        ...job.candidate,
        photoUrl: job.candidate.photo_path && fs.existsSync(job.candidate.photo_path) ? pathToFileURL(job.candidate.photo_path).href : null,
        symbolUrl: job.candidate.symbol_path && fs.existsSync(job.candidate.symbol_path) ? pathToFileURL(job.candidate.symbol_path).href : null,
        fontFamily: customFontUrl ? "'VoterSlipCustom', 'VoterSlipBengali', sans-serif" : "'VoterSlipBengali', sans-serif",
        customFontUrl,
      },
      records: (job.records || []).map((record: any) => ({
        ...record,
        cropUrl: record.cropPath ? pathToFileURL(record.cropPath).href : null,
      })),
      designKey: job.design_key,
      perPage: job.per_page,
      pageSize: job.page_size,
      orientation: job.orientation,
    };
    printWindow = new BrowserWindow({
      show: false,
      width: 1280,
      height: 1800,
      webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: false },
    });
    await printWindow.loadFile(templatePath);
    if (payload.candidate.customFontUrl) {
      const fontUrl = JSON.stringify(payload.candidate.customFontUrl);
      await printWindow.webContents.executeJavaScript(`(() => { const s=document.createElement('style'); s.textContent='@font-face{font-family:VoterSlipCustom;src:url(' + ${fontUrl} + ');font-display:block}'; document.head.appendChild(s); return true; })()`);
    }
    // Inject the application's locally-built Tailwind bundle; no remote CSS or font service is required.
    const assetsDir = path.join(app.getAppPath(), 'dist', 'assets');
    if (fs.existsSync(assetsDir)) {
      const cssFile = fs.readdirSync(assetsDir).find((name: string) => name.endsWith('.css'));
      if (cssFile) {
        const css = fs.readFileSync(path.join(assetsDir, cssFile), 'utf8');
        await printWindow.webContents.executeJavaScript(`(() => { const s=document.createElement('style'); s.id='voterslip-local-tailwind'; s.textContent=${JSON.stringify(css)}; document.head.appendChild(s); return true; })()`);
      }
    } else if (!app.isPackaged) {
      // In Vite development mode, use the locally served transformed CSS.
      await printWindow.webContents.executeJavaScript(`new Promise((resolve) => { const l=document.createElement('link'); l.rel='stylesheet'; l.href='http://127.0.0.1:5173/src/styles.css'; l.onload=()=>resolve(true); l.onerror=()=>resolve(false); document.head.appendChild(l); })`);
    }
    const result = await printWindow.webContents.executeJavaScript(
      `window.VoterSlipPro.renderBatch(${JSON.stringify(payload)})`
    );
    if (!result || result.rendered !== payload.records.length) throw new Error('HTML template did not render every voter record');
    // Wait for local crop images to finish decoding before Chromium creates the PDF.
    await printWindow.webContents.executeJavaScript(`Promise.all(Array.from(document.images).map(i => i.decode ? i.decode().catch(()=>{}) : Promise.resolve()))`);
    const pdf = await printWindow.webContents.printToPDF({
      printBackground: true,
      pageSize: (String(job.page_size || 'A4').toUpperCase() === 'LETTER' ? 'Letter' : String(job.page_size || 'A4').toUpperCase() === 'LEGAL' ? 'Legal' : 'A4') as any,
      landscape: String(job.orientation || 'portrait') === 'landscape',
      margins: { top: 0.25, bottom: 0.25, left: 0.25, right: 0.25 },
      preferCSSPageSize: true,
    });
    const outputPath = path.resolve(String(params.output_path || ''));
    if (!outputPath.toLowerCase().endsWith('.pdf')) throw new Error('Choose a PDF output path');
    fs.mkdirSync(path.dirname(outputPath), { recursive: true });
    fs.writeFileSync(outputPath, pdf);
    try {
      await callEngine('record_export_job', {
        candidate_id: params.candidate_id, candidate_name: job.candidate.name,
        template_name: job.template_name, output_path: outputPath,
        total_slips: result.rendered, total_pages: result.pages, print_mode: job.print_mode,
      });
    } catch (historyError) {
      console.error('Could not save PDF export history:', historyError);
    }
    return { output_path: outputPath, total_slips: result.rendered, total_pages: result.pages, template_name: job.template_name, print_mode: job.print_mode };
  } finally {
    if (printWindow && !printWindow.isDestroyed()) printWindow.close();
    try { await callEngine('cleanup_html_template_job', { job_dir: job.job_dir }); } catch (error) { console.error('HTML render cleanup failed:', error); }
  }
}

app.whenReady().then(() => {
  startEngine();
  createWindow();

  ipcMain.handle('rpc', async (event, method: string, params: any) => {
    if (!mainWindow || event.sender !== mainWindow.webContents) throw new Error('অননুমোদিত IPC অনুরোধ');
    if (typeof method !== 'string' || !method.trim()) throw new Error('Invalid RPC method');
    if (params !== undefined && (params === null || typeof params !== 'object' || Array.isArray(params))) throw new Error('Invalid RPC parameters');
    if (method === 'generate_html_template_pdf') return generateHtmlTemplatePdf(params || {});
    return callEngine(method, params || {});
  });
  ipcMain.handle('pick-pdf', async () => {
    const res = await dialog.showOpenDialog({ properties: ['openFile'], filters: [{ name: 'PDF Files', extensions: ['pdf'] }] });
    return res.canceled ? null : res.filePaths[0];
  });
  ipcMain.handle('pick-font', async () => {
    const res = await dialog.showOpenDialog({ properties: ['openFile'], filters: [{ name: 'Font Files', extensions: ['ttf', 'otf'] }] });
    return res.canceled ? null : res.filePaths[0];
  });
  ipcMain.handle('pick-image', async () => {
    const res = await dialog.showOpenDialog({ properties: ['openFile'], filters: [{ name: 'Images', extensions: ['png', 'jpg', 'jpeg', 'webp'] }] });
    return res.canceled ? null : res.filePaths[0];
  });
  ipcMain.handle('pick-save-pdf', async (_e, defaultName: string) => {
    const res = await dialog.showSaveDialog({ defaultPath: defaultName || 'voter_slips.pdf', filters: [{ name: 'PDF Document', extensions: ['pdf'] }] });
    return res.canceled ? null : res.filePath;
  });
  ipcMain.handle('pick-save-backup', async () => {
    const res = await dialog.showSaveDialog({
      defaultPath: 'voterslip-backup.sqlite3',
      filters: [{ name: 'VoterSlip Database Backup', extensions: ['sqlite3', 'db'] }]
    });
    return res.canceled ? null : res.filePath;
  });
  ipcMain.handle('pick-database-backup', async () => {
    const res = await dialog.showOpenDialog({
      properties: ['openFile'],
      filters: [{ name: 'VoterSlip Database Backup', extensions: ['sqlite3', 'db'] }]
    });
    return res.canceled ? null : res.filePaths[0];
  });
  ipcMain.handle('pick-folder', async () => {
    const res = await dialog.showOpenDialog({ properties: ['openDirectory'] });
    return res.canceled ? null : res.filePaths[0];
  });
  ipcMain.handle('open-path', async (_e, filePath: string) => {
    if (filePath) await shell.showItemInFolder(filePath);
  });
});

app.on('window-all-closed', () => {
  if (engineProcess) engineProcess.kill();
  if (process.platform !== 'darwin') app.quit();
});
