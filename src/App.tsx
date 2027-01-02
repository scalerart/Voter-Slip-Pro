import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  FileUp, Users, Printer, Trash2, CheckCircle2, Layers,
  Search, FolderOpen, Zap, ShieldCheck, Grid2X2, AlertTriangle, CheckSquare, Square, MapPin,
  Download, SlidersHorizontal, Eye, X, Edit3, FileText, FileCheck2, FileSpreadsheet
} from 'lucide-react';

declare global {
  interface Window {
    api: {
      rpc: (method: string, params?: any) => Promise<any>;
      pickPdf: () => Promise<string | null>;
      pickImage: () => Promise<string | null>;
      pickFont: () => Promise<string | null>;
      pickSavePdf: (defaultName?: string) => Promise<string | null>;
      pickSaveWord: (defaultName?: string) => Promise<string | null>;
      pickSaveBackup: () => Promise<string | null>;
      pickDatabaseBackup: () => Promise<string | null>;
      pickFolder: () => Promise<string | null>;
      openInFolder: (filePath: string) => Promise<void>;
    };
  }
}

const DEFAULT_TEMPLATE_LAYOUT = {
  center: { x: 1, y: 43, w: 98, h: 9 },
  area: { x: 1, y: 53, w: 98, h: 9 },
  date: { x: 1, y: 63, w: 72, h: 9 },
  ward: { x: 74, y: 63, w: 25, h: 9 },
  voter: { x: 1, y: 74, w: 98, h: 24 }
};
const LEGACY_DEFAULT_TEMPLATE_LAYOUT = {
  voter: { x: 0, y: 64, w: 68, h: 32 },
  center: { x: 1, y: 47, w: 66, h: 9 },
  area: { x: 1, y: 57, w: 42, h: 6 },
  ward: { x: 43, y: 57, w: 24, h: 6 },
  date: { x: 1, y: 43, w: 66, h: 5 }
};
const mergeTemplateLayout = (saved: any) => {
  const isLegacyDefault = !!saved && (Object.keys(LEGACY_DEFAULT_TEMPLATE_LAYOUT) as (keyof typeof LEGACY_DEFAULT_TEMPLATE_LAYOUT)[]).every(key =>
    (['x', 'y', 'w', 'h'] as const).every(field => Math.abs(Number(saved?.[key]?.[field] ?? LEGACY_DEFAULT_TEMPLATE_LAYOUT[key][field]) - LEGACY_DEFAULT_TEMPLATE_LAYOUT[key][field]) < 0.01)
  );
  const source = !saved || Object.keys(saved).length === 0 || isLegacyDefault ? DEFAULT_TEMPLATE_LAYOUT : saved;
  return Object.fromEntries(
    Object.entries(DEFAULT_TEMPLATE_LAYOUT).map(([key, fallback]) => [
      key, { ...fallback, ...(source?.[key] || {}) }
    ])
  ) as typeof DEFAULT_TEMPLATE_LAYOUT;
};
type TemplateLayer = keyof typeof DEFAULT_TEMPLATE_LAYOUT;

const toBengaliDigits = (value: unknown) => String(value ?? '').replace(/[0-9]/g, digit => '০১২৩৪৫৬৭৮৯'[Number(digit)]);

const localFileUrl = (filePath: string) => {
  const normalized = filePath.replace(/\\/g, '/');
  const absolutePath = normalized.startsWith('/') ? normalized : `/${normalized}`;
  return `file://${encodeURI(absolutePath).replace(/#/g, '%23')}`;
};

const formatBengaliDate = (value: string) => {
  const normalized = String(value || '').trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(normalized);
  if (!match) return normalized.replace(/\d/g, digit => '০১২৩৪৫৬৭৮৯'[Number(digit)]);
  const months = ['জানুয়ারি','ফেব্রুয়ারি','মার্চ','এপ্রিল','মে','জুন','জুলাই','আগস্ট','সেপ্টেম্বর','অক্টোবর','নভেম্বর','ডিসেম্বর'];
  const day = Number(match[3]), month = Number(match[2]), year = Number(match[1]);
  if (month < 1 || month > 12 || day < 1 || day > 31) return normalized;
  return `${day} ${months[month - 1]} ${year}`.replace(/\d/g, digit => '০১২৩৪৫৬৭৮৯'[Number(digit)]);
};

type SuggestionInputProps = {
  label: string;
  listId: string;
  value: string;
  options: string[];
  placeholder: string;
  onChange: (value: string) => void;
  tr: (bn: string, en: string) => string;
};

function SuggestionInput({
  label, listId, value, options, placeholder, onChange, tr
}: SuggestionInputProps) {
  const [open, setOpen] = useState(false);
  const uniqueOptions = [...new Set(options.filter(Boolean))];
  return (
    <label className="suggestion-field relative text-xs text-slate-300 flex flex-col gap-2">
      <span>{label}</span>
      <input
        value={value}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onChange={event => { onChange(event.target.value); setOpen(true); }}
        placeholder={placeholder}
        autoComplete="off"
        aria-autocomplete="list"
        aria-expanded={open && uniqueOptions.length > 0}
        className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm"
      />
      {open && uniqueOptions.length > 0 && <div className="absolute z-40 left-0 right-0 top-[calc(100%-22px)] translate-y-1 max-h-52 overflow-y-auto rounded-xl border border-slate-700 bg-slate-950 shadow-2xl">
        {uniqueOptions.map(option => <button type="button" key={option} onMouseDown={event=>event.preventDefault()} onClick={()=>{onChange(option);setOpen(false);}} className={`block w-full border-b border-slate-800/70 px-3 py-2.5 text-left text-xs last:border-0 hover:bg-emerald-500/10 hover:text-emerald-200 ${option===value?'text-emerald-300':'text-slate-200'}`}>{option}</button>)}
      </div>}
      <span className="suggestion-hint">
        {uniqueOptions.length
          ? tr(`লেখা থাকলেও ${uniqueOptions.length}টি সংরক্ষিত মানের তালিকা খুলে বাছাই করতে পারবেন`, `Open and choose from all ${uniqueOptions.length} saved suggestions while typing`)
          : tr('নতুন মান লিখুন; ইম্পোর্ট হলে পরে বাছাইয়ের জন্য সেভ থাকবে', 'Enter a new value; it will be saved for future suggestions after import')}
      </span>
    </label>
  );
}


type GeoScope = { district: string; upazila: string; unionName: string; ward: string };
const EMPTY_GEO_SCOPE: GeoScope = { district: '', upazila: '', unionName: '', ward: '' };
function filterImportsByScope(items: any[], scope: GeoScope) {
  return items.filter(item =>
    (!scope.district || item.district === scope.district) &&
    (!scope.upazila || item.upazila === scope.upazila) &&
    (!scope.unionName || item.union_name === scope.unionName) &&
    (!scope.ward || String(item.ward) === String(scope.ward))
  );
}
function GeoScopeFilter({ imports, value, onChange, tr }: {
  imports: any[]; value: GeoScope; onChange: (next: GeoScope) => void;
  tr: (bn: string, en: string) => string;
}) {
  const scoped = imports.filter(item =>
    (!value.district || item.district === value.district) &&
    (!value.upazila || item.upazila === value.upazila) &&
    (!value.unionName || item.union_name === value.unionName)
  );
  const options = (key: string) => [...new Set(scoped.map(item => item[key]).filter(Boolean))].sort((a: any,b: any)=>String(a).localeCompare(String(b),'bn'));
  const fields: [keyof GeoScope,string,string, string[]][] = [
    ['district',tr('জেলা','District'),'district',options('district')],
    ['upazila',tr('উপজেলা','Upazila'),'upazila',options('upazila')],
    ['unionName',tr('ইউনিয়ন','Union'),'union_name',options('union_name')],
    ['ward',tr('ওয়ার্ড','Ward'),'ward',options('ward')]
  ];
  return <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3">
    {fields.map(([key,label,,choices])=><label key={key} className="flex flex-col gap-1.5 text-xs text-slate-300">{label}
      <select value={value[key]} onChange={e=>onChange({...value,[key]:e.target.value,...(key==='district'?{upazila:'',unionName:'',ward:''}:key==='upazila'?{unionName:'',ward:''}:key==='unionName'?{ward:''}:{})})} className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2.5 text-sm text-white">
        <option value="">{tr('সব নির্বাচন','All')}</option>{choices.map(option=><option key={String(option)} value={String(option)}>{String(option)}</option>)}
      </select>
    </label>)}
    <div className="sm:col-span-2 xl:col-span-4 flex items-center justify-between gap-2 text-xs text-slate-400">
      <span>{tr('নির্বাচিত এলাকার তালিকা অনুযায়ী নিচের PDF-গুলো দেখানো হচ্ছে।','PDFs below are limited to the selected geographic scope.')}</span>
      <button type="button" onClick={()=>onChange(EMPTY_GEO_SCOPE)} className="shrink-0 rounded-lg border border-slate-700 px-3 py-1.5 text-slate-300">{tr('ফিল্টার রিসেট','Reset filters')}</button>
    </div>
  </div>;
}


function HouseWordExport({ imports, tr, setStatus, busy, setBusy }: {
  imports: any[];
  tr: (bn: string, en: string) => string;
  setStatus: (value: any) => void;
  busy: boolean;
  setBusy: (value: boolean) => void;
}) {
  const [selected, setSelected] = useState<number[]>([]);
  const [scope, setScope] = useState<GeoScope>(EMPTY_GEO_SCOPE);
  const scopedImports = useMemo(() => filterImportsByScope(imports, scope), [imports, scope]);
  const scopedIds = useMemo(() => selected.filter(id => scopedImports.some(item => item.id === id)), [selected, scopedImports]);
  const [records, setRecords] = useState<any[]>([]);
  const [totalRecords, setTotalRecords] = useState(0);
  const [autoCheckedCount, setAutoCheckedCount] = useState(0);
  const [attentionCount, setAttentionCount] = useState(0);
  const [search, setSearch] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [page, setPage] = useState(0);
  const pageSize = 30;
  const [loadingRecords, setLoadingRecords] = useState(false);
  const [rawTextById, setRawTextById] = useState<Record<number, string>>({});
  const [rawTextLoading, setRawTextLoading] = useState<Record<number, boolean>>({});

  useEffect(() => {
    if (imports.length && selected.length === 0) setSelected(imports.map(item => item.id));
  }, [imports]);

  const loadRecords = async () => {
    setLoadingRecords(true);
    try {
      const result = await window.api.rpc('get_house_voters_page', {
        import_ids: scopedIds, include_raw_text: false,
        offset: page * pageSize, limit: pageSize, search: searchQuery
      });
      setRecords(result?.items || []);
      setTotalRecords(Number(result?.total || 0));
      setAutoCheckedCount(Number(result?.auto_checked || 0));
      setAttentionCount(Number(result?.needs_attention || 0));
    } catch (error: any) {
      setStatus({ type: 'err', text: tr('ভোটার রেকর্ড লোড হয়নি: ', 'Could not load voter records: ') + error.message });
    } finally {
      setLoadingRecords(false);
    }
  };

  const scopeKey = scopedIds.join(',');
  useEffect(() => { setPage(0); }, [scopeKey]);
  useEffect(() => {
    const timer = setTimeout(() => setSearchQuery(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);
  useEffect(() => {
    if (scopedIds.length) loadRecords();
    else { setRecords([]); setTotalRecords(0); setAutoCheckedCount(0); setAttentionCount(0); }
  }, [scopeKey, page, searchQuery]);

  const toggleImport = (id: number) => {
    setSelected(prev => prev.includes(id) ? prev.filter(v => v !== id) : [...prev, id]);
  };
  const patchRecord = (id: number, field: string, value: any) => {
    setRecords(prev => prev.map(row => row.id === id ? { ...row, [field]: value } : row));
  };
  const saveRecord = async (record: any) => {
    setBusy(true);
    try {
      const result = await window.api.rpc('save_house_voter', { ...record, verified: false });
      setStatus({ type: 'ok', text: tr(`সিরিয়াল ${record.serial} এর সংশোধিত তথ্য সংরক্ষিত হয়েছে।`, `Updated record ${record.serial} was saved.`) });
      await loadRecords();
    } catch (error: any) {
      setStatus({ type: 'err', text: tr('তথ্য সংরক্ষণ হয়নি: ', 'Could not save data: ') + error.message });
    } finally {
      setBusy(false);
    }
  };
  const extract = async (force = false) => {
    if (!scopedIds.length) return setStatus({ type: 'warn', text: tr('নির্বাচিত এলাকার অন্তত একটি ভোটার PDF নির্বাচন করুন।', 'Select at least one voter PDF in the selected area.') });
    setBusy(true);
    setStatus({ type: 'ok', text: tr('নির্বাচিত PDF বিশ্লেষণ চলছে—প্রতি পৃষ্ঠায় একবার OCR, একই পৃষ্ঠার ফল সব ভোটারে পুনর্ব্যবহার করা হচ্ছে...', 'Analyzing selected PDFs — OCR runs once per page and the result is reused for all voters on that page...') });
    try {
      let cursor = 0;
      let firstBatch = true;
      let result: any = null;
      let batchNo = 0;
      let totalProcessed = 0;
      let totalInserted = 0;
      let totalSkipped = 0;
      let totalOcrRuns = 0;
      let totalCropOcrRuns = 0;
      let totalCachePages = 0;
      let totalElapsed = 0;
      do {
        batchNo += 1;
        result = await window.api.rpc('extract_house_voters', {
          import_ids: scopedIds, force: firstBatch && force, after_crop_id: cursor, batch_size: 30
        });
        firstBatch = false;
        cursor = Number(result.last_crop_id || cursor);
        totalProcessed += Number(result.processed || 0);
        totalInserted += Number(result.inserted || 0);
        totalSkipped += Number(result.already_exists || 0);
        totalOcrRuns += Number(result.page_ocr_runs || 0);
        totalCropOcrRuns += Number(result.crop_ocr_runs || 0);
        totalCachePages = Math.max(totalCachePages, Number(result.cached_ocr_pages || 0));
        totalElapsed += Number(result.elapsed_sec || 0);
        setStatus({ type: 'ok', text: `ধাপ ${batchNo}: ${totalProcessed}টি রেকর্ড প্রক্রিয়াকৃত, ${totalInserted}টি নতুন সংরক্ষিত; কাজ চলমান...` });
      } while (result?.has_more);
      await loadRecords();
      setStatus({
        type: result?.tesseract_available ? 'ok' : 'warn',
        text: `${result?.message || ''} মোট সময়: ${totalElapsed.toFixed(1)} সেকেন্ড; ধাপ: ${batchNo}; পৃষ্ঠা OCR: ${totalOcrRuns}; লক্ষ্যভিত্তিক Crop OCR: ${totalCropOcrRuns}; Cache পৃষ্ঠা: ${totalCachePages}; প্রক্রিয়াকৃত: ${totalProcessed}, নতুন: ${totalInserted}, আগে ছিল/বাদ: ${totalSkipped}, অটো-চেক সম্পূর্ণ: ${result?.auto_checked ?? 0}, সতর্কতা: ${result?.needs_attention ?? 0}.`
      });
    } catch (error: any) {
      setStatus({ type: 'err', text: tr('তথ্য সংগ্রহ ব্যর্থ: ', 'Data extraction failed: ') + error.message });
    } finally {
      setBusy(false);
    }
  };
  const exportWord = async () => {
    if (!scopedIds.length) return setStatus({ type: 'warn', text: tr('Word তৈরির জন্য নির্বাচিত এলাকার PDF নির্বাচন করুন।', 'Select PDFs in the chosen area to create the Word document.') });
    const output = await window.api.pickSaveWord(tr('বাড়িভিত্তিক-ভোটার-তালিকা.docx', 'House-wise-Voter-Register.docx'));
    if (!output) return;
    setBusy(true);
    try {
      // Keep extraction in separate bounded RPC calls. Previously the backend
      // performed every extraction batch inside the single Word-export RPC,
      // which could exceed the Electron request timeout on large voter lists.
      let cursor = 0;
      let batchNo = 0;
      let extraction: any = null;
      let totalProcessed = 0;
      do {
        batchNo += 1;
        const previousCursor = cursor;
        extraction = await window.api.rpc('extract_house_voters', {
          import_ids: scopedIds, force: false, after_crop_id: cursor, batch_size: 30
        });
        cursor = Number(extraction.last_crop_id || cursor);
        if (extraction.has_more && cursor <= previousCursor) {
          throw new Error('তথ্য সংগ্রহের অগ্রগতি থেমে গেছে; আবার চেষ্টা করুন।');
        }
        totalProcessed += Number(extraction.processed || 0);
        setStatus({ type: 'ok', text: `Word প্রস্তুতি: ধাপ ${batchNo}, ${totalProcessed}টি রেকর্ড পরীক্ষা হয়েছে...` });
      } while (extraction?.has_more);
      setStatus({ type: 'ok', text: 'তথ্য সংগ্রহ সম্পন্ন। Word ফাইল তৈরি হচ্ছে...' });
      const result = await window.api.rpc('export_house_word', { output_path: output, import_ids: scopedIds, extraction_complete: true });
      const reviewMessage = result.source_review_recommended
        ? ' সতর্কতা: কিছু রেকর্ডে মূল PDF দেখে পুনরায় যাচাই প্রয়োজন; স্বয়ংক্রিয় পরীক্ষা বানানের সত্যতা নিশ্চিত করে না।'
        : ' কাঠামোগত পরীক্ষা সম্পন্ন; তবুও OCR বানানের শতভাগ নিশ্চয়তা নয়।';
      setStatus({ type: result.source_review_recommended ? 'warn' : 'ok', text: `${result.total_houses}টি বাড়ি ও ${result.total_voters} জন ভোটার নিয়ে Word তৈরি হয়েছে। অটো-চেক সম্পূর্ণ: ${result.auto_checked}, সতর্কতা: ${result.needs_attention}, অসম্পূর্ণ: ${result.incomplete_records}, সম্ভাব্য ডুপ্লিকেট: ${result.duplicate_voter_numbers}.${reviewMessage}`, filePath: result.output_path });
      await window.api.openInFolder(result.output_path);
      await loadRecords();
    } catch (error: any) {
      setStatus({ type: 'err', text: tr('Word Export হয়নি: ', 'Word export failed: ') + error.message });
    } finally {
      setBusy(false);
    }
  };

  const pageCount = Math.max(1, Math.ceil(totalRecords / pageSize));
  const visible = records;
  const fields: [string,string][] = [
    ['serial',tr('ক্রমিক','Serial')],['name',tr('নাম','Name')],['voter_no',tr('ভোটার নং','Voter No.')],['father',tr('পিতা','Father')],['mother',tr('মাতা','Mother')],
    ['occupation',tr('পেশা','Occupation')],['birth_date',tr('জন্ম তারিখ','Date of birth')],['address',tr('পূর্ণ ঠিকানা','Full address')],['house_name',tr('বাড়ির নাম','House name')]
  ];

  return <div className="space-y-5">
    <div>
      <h2 className="text-2xl font-bold text-white">{tr('বাড়িভিত্তিক Word ভোটার তালিকা','House-wise Word Voter Register')}</h2>
      <p className="mt-1 text-sm text-slate-400">{tr('সম্পূর্ণ ইম্পোর্ট করা ভোটার তালিকা থেকে স্বয়ংক্রিয়ভাবে তথ্য সংগ্রহ, মান-পরীক্ষা, বাড়ি অনুযায়ী সাজানো এবং A4 Word ফাইল তৈরি করুন।','Automatically extract, validate, group and export imported voters into an A4 Word document.')}</p>
    </div>
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      {[
        [tr('নির্বাচিত PDF','Selected PDFs'),scopedIds.length],[tr('মোট রেকর্ড','Total records'),totalRecords],[tr('অটো-চেক সম্পূর্ণ','Auto-check complete'),autoCheckedCount],[tr('সতর্কতা','Needs review'),attentionCount]
      ].map(([label,value])=><div key={String(label)} className="rounded-xl border border-slate-800 bg-slate-900/60 p-3"><div className="text-xs text-slate-400">{label}</div><div className="mt-1 text-xl font-bold text-white">{value}</div></div>)}
    </div>
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-3">
      <div className="flex items-center justify-between gap-3"><h3 className="font-semibold text-white">{tr('এলাকা অনুযায়ী PDF নির্বাচন','Select PDFs by geographic area')}</h3><div className="flex gap-2"><button onClick={()=>setSelected(prev=>[...new Set([...prev,...scopedImports.map(i=>i.id)])])} className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-200">{tr('দেখানো সব নির্বাচন', 'Select shown')}</button><button onClick={()=>setSelected(prev=>prev.filter(id=>!scopedImports.some(i=>i.id===id)))} className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-200">{tr('দেখানো সব বাদ', 'Clear shown')}</button></div></div>
      <GeoScopeFilter imports={imports} value={scope} onChange={setScope} tr={tr}/>
      <div className="text-xs text-slate-400">{tr(`${scopedImports.length}টি PDF পাওয়া গেছে · ${scopedIds.length}টি কার্যকরভাবে নির্বাচিত`, `${scopedImports.length} PDFs found · ${scopedIds.length} selected in current scope`)}</div>
      {scopedImports.length ? <div className="max-h-52 overflow-y-auto grid md:grid-cols-2 gap-2">
        {scopedImports.map(imp=><label key={imp.id} className="flex items-start gap-2 rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-xs text-slate-300">
          <input type="checkbox" checked={selected.includes(imp.id)} onChange={()=>toggleImport(imp.id)} className="mt-0.5 accent-emerald-500"/>
          <span className="min-w-0"><b className="block text-slate-100">{imp.file_name}</b><span>{imp.district} / {imp.upazila} / {imp.union_name} · ওয়ার্ড {toBengaliDigits(imp.ward)} · {imp.gender === 'male' ? tr('পুরুষ', 'Male') : tr('মহিলা', 'Female')} · {imp.total_crops} জন</span></span>
        </label>)}
      </div> : <p className="text-sm text-amber-300">{tr('প্রথমে Import Voter PDF থেকে ভোটার তালিকা ইম্পোর্ট করুন।', 'Import voter lists from Import Voter PDF first.')}</p>}
      <div className="flex flex-wrap gap-2">
        <button disabled={busy || !scopedIds.length} onClick={()=>extract(false)} className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40"><FileSpreadsheet size={16}/> {tr('তথ্য সংগ্রহ / OCR চালান','Extract voter data')}</button>
        <button disabled={busy || !scopedIds.length} onClick={()=>extract(true)} className="inline-flex items-center gap-2 rounded-xl border border-amber-500/40 px-4 py-2.5 text-sm font-semibold text-amber-200 disabled:opacity-40"><FileCheck2 size={16}/> পুরোনো OCR ফলাফল নতুন করে তৈরি</button>
        <button disabled={busy || !scopedIds.length || !totalRecords} onClick={exportWord} className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40"><FileText size={16}/> {tr('Word ফাইল তৈরি করুন','Create Word document')}</button>
        <button disabled={loadingRecords || !scopedIds.length} onClick={loadRecords} className="inline-flex items-center gap-2 rounded-xl border border-slate-700 px-4 py-2.5 text-sm text-slate-200 disabled:opacity-40"><FileCheck2 size={16}/> রিফ্রেশ</button>
      </div>
      <p className="text-xs text-emerald-300">OCR উন্নয়ন: প্রথমে পৃষ্ঠা-ভিত্তিক বাংলা OCR; তথ্য অসম্পূর্ণ/অস্বাভাবিক হলে শুধু সংশ্লিষ্ট ভোটার ঘরে PSM 6 ও প্রয়োজন হলে PSM 11 দিয়ে পুনরায় OCR করা হয়। নম্বরের দৈর্ঘ্য, তারিখ ও প্রয়োজনীয় ফিল্ড পরীক্ষা করা হয়। গঠনগত স্কোর OCR-এর নির্ভুলতার শতাংশ নয়। ভোটারের নাম/নম্বরের সত্যতা নিশ্চিত করতে মূল PDF দেখে যাচাই করুন।</p>
    </section>
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3"><h3 className="font-semibold text-white">{tr('স্বয়ংক্রিয়ভাবে সংগৃহীত তথ্য · প্রয়োজনে সম্পাদনা', 'Automatically extracted data · edit if needed')}</h3><input value={search} onChange={e=>{setSearch(e.target.value);setPage(0);}} placeholder={tr("সিরিয়াল / নাম / বাড়ি খুঁজুন", "Search serial / name / house")} className="w-full sm:w-72 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"/></div>
      {loadingRecords ? <p className="p-6 text-center text-slate-400">{tr('লোড হচ্ছে...', 'Loading...')}</p> : !visible.length ? <p className="p-8 text-center text-sm text-slate-500">{tr('এখনো কোনো রেকর্ড নেই। প্রথমে তথ্য সংগ্রহ করুন।', 'No records yet. Extract the data first.')}</p> : <div className="space-y-3">
        {visible.map(row=><div key={row.id} className={`rounded-xl border p-3 ${row.verified ? 'border-emerald-500/30 bg-emerald-500/5' : 'border-amber-500/20 bg-slate-950/70'}`}>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><div className="text-xs text-slate-400">সিরিয়াল {row.serial || '—'} · {row.file_name} · পৃষ্ঠা {row.page_num || '—'} · {row.source_type === 'pdf-glyph' ? 'PDF থেকে হুবহু' : row.source_type === 'pdf-text' ? 'PDF Text Layer' : `${row.source_type.includes('crop-recovery') ? 'Focused OCR recovery' : row.source_type.includes('cached-ocr') ? 'Cached Bengali OCR' : 'Bengali OCR'} · গঠনগত স্কোর ${row.confidence}%`}</div><span className={`rounded-full px-2 py-1 text-[10px] ${row.verified ? 'bg-emerald-500/10 text-emerald-300' : 'bg-amber-500/10 text-amber-300'}`}>{row.verified ? 'অটো-চেক সম্পূর্ণ' : 'স্বয়ংক্রিয় সতর্কতা'}</span></div>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-2">
            {fields.map(([key,label])=><label key={key} className="flex flex-col gap-1 text-[11px] text-slate-400">{label}<input value={row[key] || ''} onChange={e=>patchRecord(row.id,key,e.target.value)} className="min-w-0 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-2 text-xs text-white"/></label>)}
          </div>
          <details className="mt-2 text-xs text-slate-400" onToggle={(event:any)=>{
            if (event.currentTarget.open && rawTextById[row.id] === undefined && !rawTextLoading[row.id]) {
              setRawTextLoading(prev=>({...prev,[row.id]:true}));
              window.api.rpc('get_house_voter_source', { id: row.id })
                .then((source:any)=>setRawTextById(prev=>({...prev,[row.id]:source.raw_text || ''})))
                .catch((error:any)=>setRawTextById(prev=>({...prev,[row.id]:`কাঁচা লেখা লোড হয়নি: ${error.message}`})))
                .finally(()=>setRawTextLoading(prev=>({...prev,[row.id]:false})));
            }
          }}><summary className="cursor-pointer">{tr('মূল PDF থেকে পাওয়া কাঁচা লেখা দেখুন', 'View raw text from source PDF')}</summary><pre className="mt-2 whitespace-pre-wrap rounded-lg bg-slate-950 p-3 font-sans">{rawTextLoading[row.id] ? 'লোড হচ্ছে...' : (rawTextById[row.id] ?? tr('খুললে কাঁচা লেখা লোড হবে।', 'Raw source text loads when opened.'))}</pre><button onClick={()=>row.source_path && window.api.openInFolder(row.source_path)} className="mt-2 rounded-lg border border-slate-700 px-3 py-1.5 text-[11px] text-sky-300"><FolderOpen size={13} className="mr-1 inline"/>{tr('মূল PDF ফাইল দেখুন', 'Open source PDF')}</button></details>
          <div className="mt-2 flex justify-end"><button disabled={busy} onClick={()=>saveRecord(row)} className="rounded-lg bg-emerald-700 px-3 py-2 text-xs font-semibold text-white disabled:opacity-40">{tr('সংশোধিত তথ্য সংরক্ষণ', 'Save corrected data')}</button></div>
        </div>)}
        <div className="flex items-center justify-between text-xs text-slate-400"><span>{totalRecords}টি রেকর্ড · পৃষ্ঠা {page+1}/{pageCount}</span><div className="flex gap-2"><button disabled={page===0} onClick={()=>setPage(v=>Math.max(0,v-1))} className="rounded-lg border border-slate-700 px-3 py-1.5 disabled:opacity-30">আগের</button><button disabled={page+1>=pageCount} onClick={()=>setPage(v=>Math.min(pageCount-1,v+1))} className="rounded-lg border border-slate-700 px-3 py-1.5 disabled:opacity-30">পরের</button></div></div>
      </div>}
    </section>
  </div>;
}


export default function App() {
  const [tab, setTab] = useState<'dashboard' | 'import' | 'locations' | 'candidates' | 'generate' | 'history' | 'settings' | 'houseword'>('dashboard');
  const [uiLang, setUiLang] = useState<'bn' | 'en'>(() => localStorage.getItem('voterslip-language') === 'en' ? 'en' : 'bn');
  const tr = (bn: string, en: string) => uiLang === 'bn' ? bn : en;
  useEffect(() => { localStorage.setItem('voterslip-language', uiLang); }, [uiLang]);
  const [imports, setImports] = useState<any[]>([]);
  const [candidates, setCandidates] = useState<any[]>([]);
  const [stats, setStats] = useState({ imports: 0, crops: 0, candidates: 0, exports: 0 });
  const [exportJobs, setExportJobs] = useState<any[]>([]);
  const [status, setStatus] = useState<{ type: 'ok' | 'warn' | 'err'; text: string; filePath?: string } | null>(null);
  const [busy, setBusy] = useState(false);

  // Filters
  const [searchGeo, setSearchGeo] = useState('');
  const [serialQuery, setSerialQuery] = useState('');
  const [serialResults, setSerialResults] = useState<any[]>([]);
  const [serialPreview, setSerialPreview] = useState<any | null>(null);
  const [serialSearching, setSerialSearching] = useState(false);
  const [filterGender, setFilterGender] = useState<'all' | 'male' | 'female'>('all');

  // Import form
  const [pdfPath, setPdfPath] = useState('');
  const [bulkFolderPath, setBulkFolderPath] = useState('');
  const [district, setDistrict] = useState('লক্ষ্মীপুর');
  const [upazila, setUpazila] = useState('রায়পুর');
  const [unionName, setUnionName] = useState('সোনাপুর');
  const [ward, setWard] = useState('৭');
  const [pollingCenter, setPollingCenter] = useState('');
  const [voterArea, setVoterArea] = useState('চর বগা');
  const [gender, setGender] = useState<'male' | 'female'>('male');
  const [skipFirstPage, setSkipFirstPage] = useState(true);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [cropSamples, setCropSamples] = useState<any[]>([]);
  const [storageRoot, setStorageRoot] = useState('');
  const [qualityDpi, setQualityDpi] = useState(100);
  const [pdfFontName, setPdfFontName] = useState('NotoSansBengali-Regular.ttf');
  const [pdfFontPath, setPdfFontPath] = useState('');
  const [pdfFontPreset, setPdfFontPreset] = useState<'hind' | 'noto_sans' | 'noto_serif' | 'baloo' | 'tiro' | 'kalpurush'>('noto_sans');
  const [uiFontPreset, setUiFontPreset] = useState<'noto' | 'system' | 'hind' | 'serif' | 'baloo' | 'tiro' | 'kalpurush'>(() => (localStorage.getItem('voterslip-font') as any) || 'noto');
  const [themeMode, setThemeMode] = useState<'dark' | 'light'>(() => (localStorage.getItem('voterslip-theme') === 'light' ? 'light' : 'dark'));
  const settingsLoaded = useRef(false);
  const [filterDistrict, setFilterDistrict] = useState('');
  const [filterUpazila, setFilterUpazila] = useState('');
  const [filterUnion, setFilterUnion] = useState('');
  const [filterWard, setFilterWard] = useState('');
  const [filterCenter, setFilterCenter] = useState('');

  // Candidate form
  const [editingCandidateId, setEditingCandidateId] = useState<number | null>(null);
  const [candName, setCandName] = useState('');
  const [candPos, setCandPos] = useState('');
  const [symbolName, setSymbolName] = useState('');
  const [sloganTop, setSloganTop] = useState('');
  const [electionTitle, setElectionTitle] = useState('আসন্ন ইউনিয়ন পরিষদ নির্বাচনে');
  const [areaName, setAreaName] = useState('');
  const [designStyle, setDesignStyle] = useState('style:classic');
  const [partyLine, setPartyLine] = useState('স্বতন্ত্র / দলীয় মনোনীত');
  const [symbolSlogan, setSymbolSlogan] = useState('মার্কায় ভোট দিন');
  const [printerCredit, setPrinterCredit] = useState('');
  const [electionDate, setElectionDate] = useState('');
  const [photoPath, setPhotoPath] = useState('');
  const [symbolPath, setSymbolPath] = useState('');
  const [candidateSearch, setCandidateSearch] = useState('');
  const [templatePath, setTemplatePath] = useState('');
  const [designAspect, setDesignAspect] = useState(1.5);
  const [templateLayout, setTemplateLayout] = useState(DEFAULT_TEMPLATE_LAYOUT);
  const designRef = useRef<HTMLDivElement>(null);
  const [selectedLayers, setSelectedLayers] = useState<TemplateLayer[]>([]);
  const dragRef = useRef<{ layers: TemplateLayer[]; boxes: Record<string, {x:number;y:number}>; startX: number; startY: number } | null>(null);
  const groupResizeRef = useRef<{ layers: TemplateLayer[]; initial: typeof DEFAULT_TEMPLATE_LAYOUT; bounds: {x:number;y:number;w:number;h:number}; startX:number; startY:number; handle:'nw'|'n'|'ne'|'e'|'se'|'s'|'sw'|'w' } | null>(null);
  useEffect(() => {
    let active = true;
    if (!templatePath) {
      setDesignAspect(1.5);
      return () => { active = false; };
    }
    const image = new Image();
    image.onload = () => {
      if (active && image.naturalHeight) setDesignAspect(image.naturalWidth / image.naturalHeight);
    };
    image.onerror = () => { if (active) setDesignAspect(1.5); };
    image.src = localFileUrl(templatePath);
    return () => { active = false; };
  }, [templatePath]);

  // Generate & Batch form
  const [selImport, setSelImport] = useState<number>(0);
  const [batchIds, setBatchIds] = useState<number[]>([]);
  const [batchScope, setBatchScope] = useState<GeoScope>(EMPTY_GEO_SCOPE);
  const batchScopedImports = useMemo(() => filterImportsByScope(imports, batchScope), [imports, batchScope]);
  const batchScopedIds = useMemo(() => batchIds.filter(id => batchScopedImports.some(item => item.id === id)), [batchIds, batchScopedImports]);
  const [selCandidate, setSelCandidate] = useState<number>(0);
  const [perPage, setPerPage] = useState<number>(4);
  const [pageSize, setPageSize] = useState<string>('A4');
  const [marginMm, setMarginMm] = useState(5);
  const [gapMm, setGapMm] = useState(2);
  const [orientation, setOrientation] = useState<'auto' | 'portrait' | 'landscape'>('auto');
  const [printMode, setPrintMode] = useState<'normal' | 'cut_stack'>('normal');
  const [centerOverride, setCenterOverride] = useState('');
  const [areaOverride, setAreaOverride] = useState('');
  const [wardOverride, setWardOverride] = useState('');

  const geoOptions = useMemo(() => ({
    district: [...new Set(imports.map(i => i.district).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'bn')),
    upazila: [...new Set(imports.map(i => i.upazila).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'bn')),
    union: [...new Set(imports.map(i => i.union_name).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'bn')),
    ward: [...new Set(imports.map(i => i.ward).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'bn')),
    center: [...new Set(imports.map(i => i.polling_center).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'bn')),
    area: [...new Set(imports.map(i => i.voter_area).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'bn'))
  }), [imports]);
  const [locationDistrict, setLocationDistrict] = useState('');
  const [locationUpazila, setLocationUpazila] = useState('');
  const [locationUnion, setLocationUnion] = useState('');
  const [locationWard, setLocationWard] = useState('');
  const locationHierarchy = useMemo(() => {
    const districts = [...new Set(imports.map(i => i.district).filter(Boolean))];
    const upazilas = locationDistrict
      ? [...new Set(imports.filter(i => i.district === locationDistrict).map(i => i.upazila).filter(Boolean))]
      : [];
    const unions = locationDistrict && locationUpazila
      ? [...new Set(imports.filter(i => i.district === locationDistrict && i.upazila === locationUpazila).map(i => i.union_name).filter(Boolean))]
      : [];
    const wards = locationDistrict && locationUpazila && locationUnion
      ? [...new Set(imports.filter(i => i.district === locationDistrict && i.upazila === locationUpazila && i.union_name === locationUnion).map(i => i.ward).filter(Boolean))]
      : [];
    const centers = locationDistrict && locationUpazila && locationUnion && locationWard
      ? [...new Set(imports.filter(i => i.district === locationDistrict && i.upazila === locationUpazila && i.union_name === locationUnion && i.ward === locationWard).map(i => i.polling_center).filter(Boolean))]
      : [];
    return { districts, upazilas, unions, wards, centers };
  }, [imports, locationDistrict, locationUpazila, locationUnion, locationWard]);

  const loadAll = async () => {
    try {
      const [imps, cands, st, settings, jobs] = await Promise.all([
        window.api.rpc('get_imports'),
        window.api.rpc('get_candidates'),
        window.api.rpc('get_stats'),
        window.api.rpc('get_settings'),
        window.api.rpc('get_export_jobs')
      ]);
      setImports(imps || []);
      setCandidates(cands || []);
      setExportJobs(jobs || []);
      setStats(st || { imports: 0, crops: 0, candidates: 0, exports: 0 });
      setStorageRoot(settings?.storage_root || '');
      setPdfFontName(settings?.font_family || 'NotoSansBengali-Regular.ttf');
      setPdfFontPath(settings?.pdf_font_path || '');
      setPdfFontPreset(({ 'HindSiliguri-Regular.ttf':'hind', 'NotoSansBengali-Regular.ttf':'noto_sans', 'NotoSerifBengali-Regular.ttf':'noto_serif', 'BalooDa2.ttf':'baloo', 'TiroBangla-Regular.ttf':'tiro', 'Kalpurush.ttf':'kalpurush' } as any)[settings?.font_family || ''] || 'noto_sans');
      if (!settingsLoaded.current) {
        setQualityDpi(settings?.quality_dpi || 100);
        setPageSize(settings?.default_page_size || 'A4');
        setPerPage(settings?.default_per_page || 4);
        setOrientation(settings?.default_orientation || 'auto');
        setPrintMode(settings?.default_print_mode === 'cut_stack' ? 'cut_stack' : 'normal');
        settingsLoaded.current = true;
      }
      if (imps?.length && !selImport) {
        setSelImport(imps[0].id);
        setDistrict(imps[0].district || '');
        setUpazila(imps[0].upazila || '');
        setUnionName(imps[0].union_name || '');
        setWard(toBengaliDigits(imps[0].ward || '')); 
        setPollingCenter(imps[0].polling_center || '');
        setVoterArea(imps[0].voter_area || '');
        setGender(imps[0].gender === 'female' ? 'female' : 'male');
        setCenterOverride(imps[0].polling_center || '');
        setAreaOverride(imps[0].voter_area || '');
        setWardOverride(toBengaliDigits(imps[0].ward || '')); 
      }
      if (cands?.length && !selCandidate) setSelCandidate(cands[0].id);
    } catch (e: any) {
      setStatus({ type: 'err', text: e.message });
    }
  };

  useEffect(() => { loadAll(); }, []);

  const loadPdfPreview = async (path: string) => {
    if (!path) {
      setCropSamples([]);
      return;
    }
    setPreviewLoading(true);
    try {
      // Only render up to three voter examples. Do not render/show the full page grid.
      const samples = await window.api.rpc('preview_crop_samples', {
        file_path: path, skip_first_page: skipFirstPage, sample_count: 1
      });
      setCropSamples(samples?.samples || []);
    } catch (e: any) {
      setCropSamples([]);
      setStatus({ type: 'warn', text: tr('নমুনা ক্রপ তৈরি হয়নি: ', 'Sample crop could not be created: ') + e.message });
    } finally {
      setPreviewLoading(false);
    }
  };

  useEffect(() => {
    if (pdfPath) loadPdfPreview(pdfPath);
  }, [pdfPath, skipFirstPage]);

  const filteredImports = useMemo(() => {
    return imports.filter(i => {
      if (filterGender !== 'all' && i.gender !== filterGender) return false;
      if (filterDistrict && i.district !== filterDistrict) return false;
      if (filterUpazila && i.upazila !== filterUpazila) return false;
      if (filterUnion && i.union_name !== filterUnion) return false;
      if (filterWard && i.ward !== filterWard) return false;
      if (filterCenter && i.polling_center !== filterCenter) return false;
      if (!searchGeo.trim()) return true;
      const hay = `${i.file_name || ''} ${i.district} ${i.upazila} ${i.union_name} ${toBengaliDigits(i.ward)} ${i.polling_center || ''} ${i.voter_area}`.toLowerCase();
      return hay.includes(searchGeo.trim().toLowerCase());
    });
  }, [imports, filterGender, searchGeo, filterDistrict, filterUpazila, filterUnion, filterWard, filterCenter]);

  const toggleBatch = (id: number) => {
    setBatchIds(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
  };

  const canImport = Boolean(
    pdfPath && district.trim() && upazila.trim() && unionName.trim() &&
    ward.trim() && voterArea.trim()
  );

  const downloadImportPdf = async (imp: any) => {
    const outPath = await window.api.pickSavePdf(imp.file_name || `voter-list-W${toBengaliDigits(imp.ward)}.pdf`);
    if (!outPath) return;
    setBusy(true);
    try {
      await window.api.rpc('export_import_pdf', { id: imp.id, output_path: outPath });
      setStatus({ type: 'ok', text: tr('মূল PDF ডাউনলোড হয়েছে!', 'Original PDF downloaded!'), filePath: outPath });
    } catch (e: any) {
      setStatus({ type: 'err', text: tr('ডাউনলোড ব্যর্থ: ', 'Download failed: ') + e.message });
    } finally {
      setBusy(false);
    }
  };

  const deleteImport = async (imp: any) => {
    if (!window.confirm(tr(`${imp.file_name} ডিলেট করবেন? সংশ্লিষ্ট ক্রপও মুছে যাবে।`, `Delete ${imp.file_name}? All related crops will also be removed.`))) return;
    setBusy(true);
    try {
      const res = await window.api.rpc('delete_import', { id: imp.id });
      setStatus({ type: 'ok', text: tr(tr('ইমপোর্ট ও সংশ্লিষ্ট ক্রপ সফলভাবে ডিলেট হয়েছে।', 'Import and related crops deleted successfully.'), 'Import and related crops deleted successfully.') });
      await loadAll();
    } catch (e: any) {
      setStatus({ type: 'err', text: tr('ডিলেট ব্যর্থ: ', 'Delete failed: ') + e.message });
    } finally {
      setBusy(false);
    }
  };


  const handleSerialSearch = async () => {
    if (!serialQuery.trim()) { setSerialResults([]); return; }
    setSerialSearching(true);
    try {
      const rows = await window.api.rpc('search_voter_serial', { serial: serialQuery });
      setSerialResults(rows || []); setSerialPreview(null);
      if (!rows?.length) setStatus({ type: 'warn', text: 'এই সিরিয়াল নম্বরের কোনো ভোটার পাওয়া যায়নি।' });
    } catch (e: any) { setStatus({ type: 'err', text: 'সিরিয়াল খোঁজা যায়নি: ' + e.message }); }
    finally { setSerialSearching(false); }
  };

  const handleSerialPreview = async (cropId: number) => {
    try {
      const result = await window.api.rpc('preview_voter_serial', { crop_id: cropId });
      setSerialPreview(result);
    } catch (e: any) { setStatus({ type: 'err', text: 'ভোটারের ক্রপ দেখা যায়নি: ' + e.message }); }
  };

  const [pickedJobs, setPickedJobs] = useState<number[]>([]);
  const bulkDelete = async (method: 'delete_imports' | 'delete_export_jobs', ids: number[]) => {
    if (!ids.length || !window.confirm(`${ids.length}টি ${method === 'delete_imports' ? 'তালিকা ও সংশ্লিষ্ট ভোটার তথ্য' : 'Job ও তার PDF ফাইল'} মুছে ফেলবেন? এটি ফেরত আনা যাবে না।`)) return;
    setBusy(true);
    try {
      const res = await window.api.rpc(method, { ids, delete_file: true });
      setPickedJobs([]); await loadAll();
      setStatus({ type: res.failed?.length ? 'warn' : 'ok', text: `${res.deleted}টি মুছে ফেলা হয়েছে।${res.failed?.length ? ` ${res.failed.length}টি ব্যর্থ।` : ''}` });
    } catch (e: any) { setStatus({ type: 'err', text: 'ডিলেট ব্যর্থ: ' + e.message }); }
    finally { setBusy(false); }
  };

  const handleDeleteExportJob = async (job: any) => {
    if (!window.confirm(`এই PDF Job এবং এর PDF ফাইল মুছে ফেলবেন?\n${job.output_path}`)) return;
    try {
      await window.api.rpc('delete_export_job', { id: job.id, delete_file: true });
      await loadAll();
      setStatus({ type: 'ok', text: tr(tr('PDF Job ও ফাইল মুছে ফেলা হয়েছে।', 'PDF job and file deleted.'), 'PDF job and file deleted.') });
    } catch (e: any) { setStatus({ type: 'err', text: 'Job মুছতে সমস্যা: ' + e.message }); }
  };

  const handleUpdateImportMetadata = async () => {
    if (!selImport) return setStatus({ type: 'warn', text: 'আগে তালিকা ট্যাব থেকে একটি ভোটার তালিকা নির্বাচন করুন।' });
    setBusy(true);
    try {
      await window.api.rpc('update_import_metadata', {
        import_id: selImport, district, upazila, union_name: unionName,
        ward, polling_center: pollingCenter, voter_area: voterArea, gender
      });
      await loadAll();
      setCenterOverride(pollingCenter);
      setAreaOverride(voterArea);
      setWardOverride(ward);
      setStatus({ type: 'ok', text: 'নির্বাচিত ভোটার তালিকার কেন্দ্র, এলাকা ও ওয়ার্ডের তথ্য আপডেট হয়েছে।' });
    } catch (e: any) {
      setStatus({ type: 'err', text: 'তথ্য আপডেট হয়নি: ' + e.message });
    } finally {
      setBusy(false);
    }
  };

  const handleBulkFolderImport = async () => {
    if (!bulkFolderPath) return setStatus({ type: 'warn', text: 'প্রথমে একটি ইউনিয়নের PDF ফোল্ডার নির্বাচন করুন।' });
    setBusy(true);
    setStatus({ type: 'ok', text: 'ফোল্ডারের PDF স্ক্যান হচ্ছে; প্রতিটি ফাইলের প্রথম পাতা থেকে জেলা, উপজেলা, ইউনিয়ন, ওয়ার্ড ও লিঙ্গ শনাক্ত করা হচ্ছে...' });
    try {
      const result = await window.api.rpc('bulk_import_folder', { folder_path: bulkFolderPath, skip_first_page: skipFirstPage, dpi: 155 });
      await loadAll();
      const summary = `ফোল্ডার প্রসেস সম্পন্ন: মোট ${result.found}টি PDF; নতুন ইম্পোর্ট ${result.imported}টি; ডুপ্লিকেট ${result.duplicates}টি; পরিচয় শনাক্ত না হওয়ায় বাদ ${result.skipped}টি; ব্যর্থ ${result.failed}টি; সময় ${result.elapsed_sec} সেকেন্ড।`;
      setStatus({ type: result.failed || result.skipped ? 'warn' : 'ok', text: summary });
      if (result.items?.some((item: any) => item.status === 'needs_metadata' || item.status === 'failed')) {
        const details = result.items.filter((item: any) => item.status === 'needs_metadata' || item.status === 'failed')
          .map((item: any) => `${item.file_name}: ${item.message || (item.missing || []).join(', ')}`).join('\n');
        window.alert(summary + '\n\nযেসব ফাইল স্বয়ংক্রিয়ভাবে শ্রেণিবিন্যাস হয়নি:\n' + details);
      }
    } catch (error: any) {
      setStatus({ type: 'err', text: 'ফোল্ডার ইম্পোর্ট ব্যর্থ: ' + error.message });
    } finally { setBusy(false); }
  };

  const handleImport = async () => {
    if (!pdfPath) return setStatus({ type: 'warn', text: 'প্রথমে একটি ভোটার তালিকা PDF নির্বাচন করুন।' });
    if (!district.trim() || !upazila.trim() || !unionName.trim() || !ward.trim() || !voterArea.trim()) {
      return setStatus({ type: 'warn', text: 'জেলা, উপজেলা, ইউনিয়ন, ওয়ার্ড ও ভোটার এলাকা নির্বাচন করুন অথবা লিখুন।' });
    }
    setBusy(true);
    setStatus({ type: 'ok', text: 'বর্ডার-ছাড়া ক্রপ ও SHA-256 চেক চলছে...' });
    try {
      const res = await window.api.rpc('import_pdf', {
        file_path: pdfPath, district, upazila, union_name: unionName,
        ward, polling_center: pollingCenter, voter_area: voterArea,
        gender, cols: 0, rows: 0, skip_first_page: skipFirstPage, dpi: 155
      });
      setStatus({ type: res.duplicate ? 'warn' : 'ok', text: res.message || `${res.elapsed_sec}s-এ ${res.total_crops}টি ভোটার Crop প্রস্তুত হয়েছে; OCR-এ ${res.ocr_pages_processed || 0}টি পৃষ্ঠা প্রসেস হয়েছে।` });
      await loadAll();
    } catch (e: any) {
      setStatus({ type: 'err', text: 'ইম্পোর্ট এরর: ' + e.message });
    } finally {
      setBusy(false);
    }
  };


  const handleSaveCandidate = async () => {
    if (!candName.trim()) return setStatus({ type: 'warn', text: 'প্রার্থীর নাম লিখুন।' });
    setBusy(true);
    try {
      await window.api.rpc('save_candidate', {
        ...(editingCandidateId ? { id: editingCandidateId } : {}), name: candName, position: candPos, symbol_name: symbolName,
        slogan_top: sloganTop, theme_accent: designStyle, election_date: electionDate, photo_path: photoPath, symbol_path: symbolPath,
        template_path: templatePath, template_layout: JSON.stringify(templateLayout),
        election_title: electionTitle, area_name: areaName,
        party_line: partyLine, symbol_slogan: symbolSlogan, printer_credit: printerCredit
      });
      const wasEditing = !!editingCandidateId;
      setEditingCandidateId(null); setCandName(''); setCandPos(''); setSymbolName(''); setSloganTop('');
      setPhotoPath(''); setSymbolPath(''); setTemplatePath(''); setElectionDate('');
      setAreaName(''); setPrinterCredit(''); setPartyLine('স্বতন্ত্র / দলীয় মনোনীত'); setSymbolSlogan('মার্কায় ভোট দিন'); setElectionTitle('আসন্ন ইউনিয়ন পরিষদ নির্বাচনে');
      setTemplateLayout(DEFAULT_TEMPLATE_LAYOUT);
      setStatus({ type: 'ok', text: wasEditing ? 'প্রার্থীর তথ্য আপডেট হয়েছে!' : 'প্রার্থী প্রোফাইল সফলভাবে সেভ হয়েছে!' });
      await loadAll();
    } catch (e: any) {
      setStatus({ type: 'err', text: 'এরর: ' + e.message });
    } finally {
      setBusy(false);
    }
  };

  const handleGenerate = async () => {
    if (!selImport || !selCandidate) return setStatus({ type: 'warn', text: 'ভোটার তালিকা এবং প্রার্থী নির্বাচন করুন।' });
    const impObj = imports.find(i => i.id === selImport);
    const outPath = await window.api.pickSavePdf(`VoterSlips_Ward${toBengaliDigits(impObj?.ward || 'All')}_${perPage}up.pdf`);
    if (!outPath) return;
    setBusy(true);
    setStatus({ type: 'ok', text: 'আপনার নির্বাচিত স্লিপ ডিজাইন অনুযায়ী PDF তৈরি হচ্ছে...' });
    try {
      const res = await window.api.rpc('generate_pdf', {
        import_id: selImport, candidate_id: selCandidate, output_path: outPath,
        per_page: perPage, page_size: pageSize, orientation, quality_dpi: qualityDpi,
        print_mode: printMode, margin_mm: marginMm, gap_mm: gapMm
        // Batch exports must use each import's own saved centre, area and ward.
        // The single-PDF override fields above are intentionally not forwarded.
      });
      const candidate = candidates.find(c => c.id === selCandidate);
      await window.api.rpc('record_export_job', {
        candidate_id: selCandidate, candidate_name: candidate?.name || '',
        template_name: candidate?.template_path ? 'Uploaded slip design' : 'Standard voter slip',
        output_path: res.output_path, total_slips: res.total_slips,
        total_pages: res.total_pages, print_mode: printMode
      });
      await loadAll();
      setStatus({ type: 'ok', text: `${res.total_slips}টি স্লিপ (${res.total_pages} পৃষ্ঠা) ${res.elapsed_sec}s-এ তৈরি হয়েছে।`, filePath: res.output_path });
    } catch (e: any) { setStatus({ type: 'err', text: 'PDF এরর: ' + e.message }); }
    finally { setBusy(false); }
  };

  const handleBatchGenerate = async () => {
    if (!batchScopedIds.length || !selCandidate) return setStatus({ type: 'warn', text: 'ব্যাচ এক্সপোর্টের জন্য অন্তত ১টি তালিকা ও ১টি প্রার্থী নির্বাচন করুন।' });
    const outDir = await window.api.pickFolder();
    if (!outDir) return;
    setBusy(true);
    setStatus({ type: 'ok', text: `${batchScopedIds.length}টি তালিকার PDF তৈরি হচ্ছে...` });
    try {
      const res = await window.api.rpc('generate_batch_pdfs', {
        import_ids: batchScopedIds, candidate_id: selCandidate, output_dir: outDir,
        per_page: perPage, page_size: pageSize, orientation, quality_dpi: qualityDpi,
        print_mode: printMode, margin_mm: marginMm, gap_mm: gapMm,
        polling_center: centerOverride, voter_area: areaOverride, ward: wardOverride
      });
      const candidate = candidates.find(c => c.id === selCandidate);
      await loadAll();
      setStatus({ type: res.failed?.length ? 'warn' : 'ok', text: `ব্যাচ সম্পন্ন: ${res.files_generated}টি PDF, ${res.total_slips}টি স্লিপ। ${res.failed?.length ? `${res.failed.length}টি তালিকায় সমস্যা হয়েছে।` : ''}`, filePath: outDir });
    } catch (e: any) { setStatus({ type: 'err', text: 'ব্যাচ এরর: ' + e.message }); }
    finally { setBusy(false); }
  };

  useEffect(() => {
    document.documentElement.dataset.theme = themeMode;
    document.documentElement.dataset.font = uiFontPreset;
    localStorage.setItem('voterslip-font', uiFontPreset);
    localStorage.setItem('voterslip-theme', themeMode);
  }, [themeMode, uiFontPreset]);

  const handleBuiltinFont = async (fontKey: 'hind' | 'noto_sans' | 'noto_serif' | 'baloo' | 'tiro' | 'kalpurush') => {
    try {
      const saved = await window.api.rpc('select_builtin_pdf_font', { font_key: fontKey });
      setPdfFontPath(saved.font_path);
      setPdfFontName(saved.font_name);
      setPdfFontPreset(fontKey);
      setStatus({ type: 'ok', text: 'PDF ফন্ট পরিবর্তন হয়েছে: ' + saved.font_name });
    } catch (e: any) { setStatus({ type: 'err', text: e.message }); }
  };

  const handleSelectPdfFont = async () => {
    const fontPath = await window.api.pickFont();
    if (!fontPath) return;
    try {
      const saved = await window.api.rpc('set_pdf_font', { font_path: fontPath });
      setPdfFontPath(saved.font_path);
      setPdfFontName(saved.font_name);
      setStatus({ type: 'ok', text: tr('PDF ফন্ট পরিবর্তন হয়েছে: ', 'PDF font changed: ') + saved.font_name });
    } catch (e: any) { setStatus({ type: 'err', text: e.message }); }
  };

  const handleSaveSettings = async () => {
    try {
      await window.api.rpc('save_pdf_settings', {
        quality_dpi: qualityDpi,
        default_page_size: pageSize,
        default_per_page: perPage,
        default_orientation: orientation,
        default_print_mode: printMode
      });
      setStatus({ type: 'ok', text: tr('PDF সেটিংস সংরক্ষিত হয়েছে।', 'PDF settings saved.') });
    } catch (e: any) {
      setStatus({ type: 'err', text: tr('সেটিংস সংরক্ষণ হয়নি: ', 'Settings were not saved: ') + e.message });
    }
  };

  const handleDatabaseBackup = async () => {
    const outputPath = await window.api.pickSaveBackup();
    if (!outputPath) return;
    try {
      await window.api.rpc('backup_database', { output_path: outputPath });
      setStatus({ type: 'ok', text: tr('ডাটাবেস ব্যাকআপ তৈরি হয়েছে। PDF ফাইলগুলো তাদের সংরক্ষণ ফোল্ডারে আলাদাভাবে রাখুন।', 'Database backup created. Keep source PDFs in their storage folder separately.'), filePath: outputPath });
    } catch (e: any) {
      setStatus({ type: 'err', text: tr('ব্যাকআপ তৈরি হয়নি: ', 'Backup failed: ') + e.message });
    }
  };

  const handleDatabaseRestore = async () => {
    const inputPath = await window.api.pickDatabaseBackup();
    if (!inputPath) return;
    if (!window.confirm(tr('বর্তমান তালিকা ও প্রার্থী ডাটাবেস ব্যাকআপ দিয়ে প্রতিস্থাপন হবে। চালিয়ে যাবেন?', 'The current lists and candidates database will be replaced by this backup. Continue?'))) return;
    try {
      await window.api.rpc('restore_database', { input_path: inputPath });
      settingsLoaded.current = false;
      await loadAll();
      setStatus({ type: 'ok', text: tr('ডাটাবেস Restore সম্পন্ন হয়েছে।', 'Database restore completed.') });
    } catch (e: any) {
      setStatus({ type: 'err', text: tr('Restore ব্যর্থ: ', 'Restore failed: ') + e.message });
    }
  };

  const startEditCandidate = (c: any) => {
    setEditingCandidateId(c.id); setCandName(c.name || ''); setCandPos(c.position || '');
    setSymbolName(c.symbol_name || ''); setDesignStyle(c.theme_accent === 'style:bw' ? 'style:bw' : 'style:classic'); setSloganTop(c.slogan_top || '');
    setElectionDate(c.election_date || '');
    setElectionTitle(c.election_title || 'আসন্ন ইউনিয়ন পরিষদ নির্বাচনে');
    setAreaName(c.area_name || ''); setPartyLine(c.party_line || 'স্বতন্ত্র / দলীয় মনোনীত');
    setSymbolSlogan(c.symbol_slogan || 'মার্কায় ভোট দিন'); setPrinterCredit(c.printer_credit || '');
    setPhotoPath(c.photo_path || ''); setSymbolPath(c.symbol_path || '');
    setTemplatePath(c.template_path || '');
    try {
      const saved = JSON.parse(c.template_layout || '{}');
      setTemplateLayout(mergeTemplateLayout(saved));
    } catch {
      setTemplateLayout(DEFAULT_TEMPLATE_LAYOUT);
    }
    setTab('candidates');
  };

  const selectedImpObj = imports.find(i => i.id === selImport);
  const selectedCandObj = candidates.find(c => c.id === selCandidate);
  const [selectedTemplateAspect, setSelectedTemplateAspect] = useState(0);
  useEffect(() => {
    let active = true;
    if (!selectedCandObj?.template_path) {
      setSelectedTemplateAspect(0);
      return () => { active = false; };
    }
    const image = new Image();
    image.onload = () => {
      if (active && image.naturalHeight) setSelectedTemplateAspect(image.naturalWidth / image.naturalHeight);
    };
    image.onerror = () => { if (active) setSelectedTemplateAspect(0); };
    image.src = localFileUrl(selectedCandObj.template_path);
    return () => { active = false; };
  }, [selectedCandObj?.template_path]);
  const previewGrid = useMemo(() => {
    const paperSizes: Record<string, [number, number]> = {
      A4: [595.27, 841.89], LEGAL: [612, 1008], LETTER: [612, 792]
    };
    let [pageW, pageH] = paperSizes[pageSize] || paperSizes.A4;
    if (orientation === 'landscape' && pageW < pageH) [pageW, pageH] = [pageH, pageW];
    else if (orientation === 'portrait' && pageW > pageH) [pageW, pageH] = [pageH, pageW];
    else if (orientation === 'auto' && selectedTemplateAspect > 1 && pageW < pageH) [pageW, pageH] = [pageH, pageW];
    const margin = marginMm * 72 / 25.4;
    const gap = gapMm * 72 / 25.4;
    let cols = perPage === 1 ? 1 : perPage === 2 ? 1 : 2;
    let rows = perPage === 1 ? 1 : perPage === 2 ? 2 : perPage / cols;
    if (orientation !== 'portrait' && selectedTemplateAspect > 0) {
      let bestScore = Number.POSITIVE_INFINITY;
      for (let candidateCols = 1; candidateCols <= perPage; candidateCols += 1) {
        if (perPage % candidateCols) continue;
        const candidateRows = perPage / candidateCols;
        const cellW = (pageW - 2 * margin - (candidateCols - 1) * gap) / candidateCols;
        const cellH = (pageH - 2 * margin - (candidateRows - 1) * gap) / candidateRows;
        const score = Math.abs(cellW / cellH - selectedTemplateAspect);
        if (score < bestScore) {
          bestScore = score;
          cols = candidateCols;
          rows = candidateRows;
        }
      }
    }
    return { cols, rows, pageW, pageH };
  }, [pageSize, perPage, marginMm, gapMm, selectedTemplateAspect, orientation]);
  const selectedTemplateLayout = useMemo(() => {
    try {
      const saved = JSON.parse(selectedCandObj?.template_layout || '{}');
      return mergeTemplateLayout(saved);
    } catch {
      return DEFAULT_TEMPLATE_LAYOUT;
    }
  }, [selectedCandObj?.template_layout]);
  const selectImport = (id: number) => {
    setSelImport(id);
    const imp = imports.find(item => item.id === id);
    setCenterOverride(imp?.polling_center || '');
    setAreaOverride(imp?.voter_area || '');
    setWardOverride(toBengaliDigits(imp?.ward || '')); 
    if (imp) {
      setDistrict(imp.district || '');
      setUpazila(imp.upazila || '');
      setUnionName(imp.union_name || '');
      setWard(toBengaliDigits(imp.ward || '')); 
      setPollingCenter(imp.polling_center || '');
      setVoterArea(imp.voter_area || '');
      setGender(imp.gender === 'female' ? 'female' : 'male');
    }
  };

  const handleDesignPointerDown = (event: React.PointerEvent, layer: TemplateLayer) => {
    event.preventDefault();
    event.stopPropagation();
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    const additive = event.ctrlKey || event.metaKey || event.shiftKey;
    let layers = selectedLayers;
    if (additive) {
      layers = selectedLayers.includes(layer)
        ? selectedLayers.filter(item => item !== layer)
        : [...selectedLayers, layer];
      setSelectedLayers(layers);
      // Ctrl/Shift-click is a selection gesture; do not accidentally move the group.
      if (!layers.includes(layer)) { dragRef.current = null; return; }
    } else if (!selectedLayers.includes(layer)) {
      layers = [layer];
      setSelectedLayers(layers);
    }
    const boxes: Record<string, {x:number;y:number}> = {};
    layers.forEach(key => { boxes[key] = { x: templateLayout[key].x, y: templateLayout[key].y }; });
    dragRef.current = { layers: [...layers], boxes, startX: event.clientX, startY: event.clientY };
  };
  const handleDesignPointerMove = (event: React.PointerEvent) => {
    const drag = dragRef.current;
    const resize = groupResizeRef.current;
    const bounds = designRef.current?.getBoundingClientRect();
    if (!bounds || !bounds.width || !bounds.height) return;
    if (drag) {
      const dx = (event.clientX - drag.startX) / bounds.width * 100;
      const dy = (event.clientY - drag.startY) / bounds.height * 100;
      setTemplateLayout(prev => {
        const next = { ...prev };
        const minX = Math.min(...drag.layers.map(key => drag.boxes[key].x));
        const minY = Math.min(...drag.layers.map(key => drag.boxes[key].y));
        const maxX = Math.max(...drag.layers.map(key => drag.boxes[key].x + prev[key].w));
        const maxY = Math.max(...drag.layers.map(key => drag.boxes[key].y + prev[key].h));
        const moveX = Math.max(-minX, Math.min(100 - maxX, dx));
        const moveY = Math.max(-minY, Math.min(100 - maxY, dy));
        drag.layers.forEach(key => {
          next[key] = { ...prev[key], x: drag.boxes[key].x + moveX, y: drag.boxes[key].y + moveY };
        });
        return next;
      });
    } else if (resize) {
      const dx = (event.clientX - resize.startX) / bounds.width * 100;
      const dy = (event.clientY - resize.startY) / bounds.height * 100;
      const b = resize.bounds;
      let x = b.x, y = b.y, w = b.w, h = b.h;
      if (resize.handle.includes('w')) { const right = b.x + b.w; x = Math.max(0, Math.min(right - 1, b.x + dx)); w = right - x; }
      if (resize.handle.includes('e')) w = Math.max(1, Math.min(100 - b.x, b.w + dx));
      if (resize.handle.includes('n')) { const bottom = b.y + b.h; y = Math.max(0, Math.min(bottom - 1, b.y + dy)); h = bottom - y; }
      if (resize.handle.includes('s')) h = Math.max(1, Math.min(100 - b.y, b.h + dy));
      const sx = w / Math.max(0.001, b.w), sy = h / Math.max(0.001, b.h);
      setTemplateLayout(prev => {
        const next = { ...prev };
        resize.layers.forEach(key => {
          const original = resize.initial[key];
          next[key] = {
            x: Math.max(0, Math.min(100 - original.w * sx, x + (original.x - b.x) * sx)),
            y: Math.max(0, Math.min(100 - original.h * sy, y + (original.y - b.y) * sy)),
            w: Math.max(0.5, Math.min(100, original.w * sx)),
            h: Math.max(0.5, Math.min(100, original.h * sy))
          };
        });
        return next;
      });
    }
  };
  const handleGroupResizePointerDown = (event: React.PointerEvent, handle: 'nw'|'n'|'ne'|'e'|'se'|'s'|'sw'|'w') => {
    event.preventDefault();
    event.stopPropagation();
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    const layers = [...selectedLayers];
    if (!layers.length) return;
    const xs = layers.map(key => templateLayout[key].x);
    const ys = layers.map(key => templateLayout[key].y);
    const rights = layers.map(key => templateLayout[key].x + templateLayout[key].w);
    const bottoms = layers.map(key => templateLayout[key].y + templateLayout[key].h);
    const box = { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...rights) - Math.min(...xs), h: Math.max(...bottoms) - Math.min(...ys) };
    groupResizeRef.current = { layers, initial: { ...templateLayout }, bounds: box, startX: event.clientX, startY: event.clientY, handle };
    dragRef.current = null;
  };
  const handleDesignPointerUp = () => { dragRef.current = null; groupResizeRef.current = null; };
  const updateSelectedGeometry = (mode: 'scale' | 'horizontal', factor: number) => {
    const targets = selectedLayers.length ? selectedLayers : (Object.keys(DEFAULT_TEMPLATE_LAYOUT) as TemplateLayer[]);
    setSelectedLayers(targets);
    setTemplateLayout(prev => {
      const next = { ...prev };
      targets.forEach(key => {
        const box = prev[key];
        const w = Math.max(1, Math.min(100, box.w * factor));
        if (mode === 'scale') {
          const h = Math.max(1, Math.min(100, box.h * factor));
          next[key] = {
            x: Math.max(0, Math.min(100 - w, box.x + (box.w - w) / 2)),
            y: Math.max(0, Math.min(100 - h, box.y + (box.h - h) / 2)), w, h
          };
        } else {
          next[key] = { ...box, x: Math.max(0, Math.min(100 - w, box.x + (box.w - w) / 2)), w };
        }
      });
      return next;
    });
  };
  const selectedGroupBounds = useMemo(() => {
    if (!selectedLayers.length) return null;
    const boxes = selectedLayers.map(key => templateLayout[key]);
    const x = Math.min(...boxes.map(box => box.x));
    const y = Math.min(...boxes.map(box => box.y));
    const right = Math.max(...boxes.map(box => box.x + box.w));
    const bottom = Math.max(...boxes.map(box => box.y + box.h));
    return { x, y, w: right - x, h: bottom - y };
  }, [selectedLayers, templateLayout]);

  return (
    <div className="app-shell flex h-screen overflow-hidden" data-theme={themeMode}>
      <aside className="app-sidebar w-60 xl:w-64 shrink-0 border-r p-4 xl:p-5 flex flex-col justify-between">
        <div>
          <div className="brand-lockup flex items-center gap-3 mb-8 px-1">
            <img src="./brand-icon.png" alt="VoterSlip Pro" className="w-11 h-11 rounded-2xl shadow-lg shadow-emerald-500/20" />
            <div>
              <div className="flex items-center gap-1.5">
                <h1 className="font-bold text-lg">VoterSlip Pro</h1>
              </div>
              <p className="text-xs">Polling & Batch Suite</p>
              <p className="text-[10px] text-emerald-300/80">Publisher: ABDUL KADIR</p>
            </div>
          </div>

          <div className="nav-section-label">{tr('ওয়ার্কস্পেস', 'WORKSPACE')}</div>
          <nav className="space-y-1.5">
            {[
              { id: 'dashboard', label: tr('ড্যাশবোর্ড', 'Dashboard'), icon: Grid2X2 },
              { id: 'import', label: tr('ভোটার PDF Import', 'Import Voter PDF'), icon: FileUp },
              { id: 'locations', label: tr('Voter Database', 'Voter Database'), icon: Users },
              { id: 'candidates', label: tr('প্রার্থী প্রোফাইল', 'Candidate Profiles'), icon: Layers },
              { id: 'generate', label: tr('স্লিপ তৈরি ও প্রিন্ট', 'Create Slips & Print'), icon: Printer },
              { id: 'houseword', label: tr('বাড়িভিত্তিক Word তালিকা', 'House-wise Word List'), icon: FileText },
              { id: 'history', label: tr('ইতিহাস ও কাজ', 'History & Jobs'), icon: CheckCircle2 },
              { id: 'settings', label: tr('সেটিংস', 'Settings'), icon: SlidersHorizontal },
            ].map(item => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  title={item.label}
                  aria-label={item.label}
                  onClick={() => setTab(item.id as any)}
                  className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-all ${
                    active ? 'nav-item-active'
                      : 'nav-item-idle'
                  }`}
                >
                  <Icon size={18} /> {item.label}
                </button>
              );
            })}
          </nav>

          <div className="sidebar-metrics mt-7 grid grid-cols-2 gap-2.5">
            <div className="metric-tile rounded-xl border p-3">
              <div className="text-[11px] text-slate-400">{tr('মোট স্লিপ', 'Total slips')}</div>
              <div className="text-lg font-bold text-emerald-400 mt-0.5">{stats.crops}</div>
            </div>
            <div className="metric-tile rounded-xl border p-3">
              <div className="text-[11px] text-slate-400">{tr('তালিকা', 'Lists')}</div>
              <div className="text-lg font-bold text-amber-400 mt-0.5">{stats.imports}</div>
            </div>
          </div>
        </div>

        <div className="security-note rounded-2xl p-3.5 text-xs border">
          <div className="flex items-center gap-1.5 font-semibold mb-1">
            <ShieldCheck size={15} /> SHA-256 + Center DB
          </div>
          {tr('ইউনিয়ন, ওয়ার্ড, কেন্দ্র ও লিঙ্গ ধরে সেভ থাকে।', 'Saved by union, ward, polling centre and gender.')}
        </div>
      </aside>

      <main className="app-main min-w-0 flex-1 overflow-y-auto">
        <div className="app-topbar sticky top-0 z-30 flex items-center justify-between gap-4 px-6 lg:px-8">
          <div className="min-w-0"><div className="topbar-eyebrow">VOTERSLIP PRO <span>/</span> WORKSPACE</div><div className="topbar-title">{({dashboard:tr('ড্যাশবোর্ড','Dashboard'),import:tr('ভোটার PDF Import','Import Voter PDF'),locations:tr('ভোটার ডেটাবেস','Voter Database'),candidates:tr('প্রার্থী প্রোফাইল','Candidate Profiles'),generate:tr('স্লিপ তৈরি ও প্রিন্ট','Create Slips & Print'),history:tr('ইতিহাস ও কাজ','History & Jobs'),settings:tr('সেটিংস','Settings'),houseword:tr('বাড়িভিত্তিক Word তালিকা','House-wise Word List')} as Record<string,string>)[tab]}</div></div>
          <div className="topbar-actions flex items-center gap-2">
          <button
            onClick={() => setUiLang(uiLang === 'bn' ? 'en' : 'bn')}
            title={tr('ভাষা পরিবর্তন', 'Change language')}
            className="topbar-control"
          >{uiLang === 'bn' ? 'বাংলা / EN' : 'EN / বাংলা'}</button>
          <button
            onClick={() => setThemeMode(themeMode === 'dark' ? 'light' : 'dark')}
            title={tr('Light / Dark Mode পরিবর্তন', 'Toggle Light / Dark Mode')}
            className="topbar-control"
          >{themeMode === 'dark' ? '☀ Light' : '☾ Dark'}</button>
          <button
            onClick={handleSelectPdfFont}
            title={tr('PDF-এর ফন্ট পরিবর্তন', 'Change PDF font')}
            className="topbar-control"
          >Aa {tr('ফন্ট', 'Font')}</button>
          </div>
        </div>
        <div className="page-content px-6 pb-8 pt-6 lg:px-8">
        {status && (
          <div className={`flex items-center justify-between gap-3 rounded-2xl border px-4 py-3.5 text-sm ${
            status.type === 'err' ? 'border-rose-500/30 bg-rose-500/10 text-rose-200'
              : status.type === 'warn' ? 'border-amber-500/30 bg-amber-500/10 text-amber-200'
              : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
          }`}>
            <div className="flex items-center gap-2.5">
              {status.type === 'err' ? <AlertTriangle size={17} /> : <CheckCircle2 size={17} />}
              <span>{status.text}</span>
            </div>
            {status.filePath && (
              <button onClick={() => window.api.openInFolder(status.filePath!)} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/20 text-emerald-200 text-xs font-semibold">
                <FolderOpen size={14} /> {tr('ফোল্ডার খুলুন', 'Open folder')}
              </button>
            )}
          </div>
        )}
        <datalist id="district-options">{geoOptions.district.map(v => <option key={v} value={v} />)}</datalist>
        <datalist id="upazila-options">{geoOptions.upazila.map(v => <option key={v} value={v} />)}</datalist>
        <datalist id="union-options">{geoOptions.union.map(v => <option key={v} value={v} />)}</datalist>
        <datalist id="ward-options">{geoOptions.ward.map(v => <option key={v} value={v} />)}</datalist>
        <datalist id="center-options">{geoOptions.center.map(v => <option key={v} value={v} />)}</datalist>
        <datalist id="area-options">{geoOptions.area.map(v => <option key={v} value={v} />)}</datalist>

        {tab === 'dashboard' && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div><p className="text-xs font-semibold uppercase tracking-[.18em] text-emerald-400">VoterSlip Pro Workspace · ABDUL KADIR</p><h2 className="mt-1 text-3xl font-bold text-white">{tr('স্বাগতম', 'Welcome back')}</h2><p className="mt-1 text-sm text-slate-400">{tr('আপনার ভোটার তালিকা, প্রার্থী ও PDF Export এক জায়গায় পরিচালনা করুন।', 'Manage voter lists, candidate profiles and PDF exports in one workspace.')}</p></div>
              <button onClick={() => setTab('import')} className="rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500"><FileUp size={16} className="mr-2 inline"/>{tr('PDF Import', 'Import PDF')}</button>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {[{label:tr('ভোটার তালিকা','Voter lists'),value:stats.imports,icon:FileUp},{label:tr('মোট ভোটার Crop','Voter records'),value:stats.crops,icon:Users},{label:tr('প্রার্থী প্রোফাইল','Candidates'),value:stats.candidates,icon:Layers},{label:tr('PDF Export Jobs','PDF exports'),value:stats.exports,icon:Printer}].map((item:any)=><div key={item.label} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5"><div className="flex items-center justify-between text-slate-400"><span className="text-xs">{item.label}</span><item.icon size={18}/></div><div className="mt-3 text-3xl font-bold text-white">{Number(item.value||0).toLocaleString()}</div></div>)}
            </div>
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
              <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5"><h3 className="font-semibold text-white">{tr('দ্রুত কাজ শুরু করুন','Quick actions')}</h3><div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2"><button onClick={()=>setTab('import')} className="rounded-xl border border-slate-700 bg-slate-950 p-3 text-left text-sm text-slate-200 hover:border-emerald-500/50"><FileUp className="mb-2 text-emerald-400"/>Import Voter PDF</button><button onClick={()=>setTab('locations')} className="rounded-xl border border-slate-700 bg-slate-950 p-3 text-left text-sm text-slate-200 hover:border-emerald-500/50"><Users className="mb-2 text-emerald-400"/>Voter Database</button><button onClick={()=>setTab('candidates')} className="rounded-xl border border-slate-700 bg-slate-950 p-3 text-left text-sm text-slate-200 hover:border-emerald-500/50"><Layers className="mb-2 text-emerald-400"/>Candidate Profiles</button><button onClick={()=>setTab('generate')} className="rounded-xl border border-slate-700 bg-slate-950 p-3 text-left text-sm text-slate-200 hover:border-emerald-500/50"><Printer className="mb-2 text-emerald-400"/>Create / Export Slips</button></div></div>
              <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5"><div className="flex items-center justify-between"><h3 className="font-semibold text-white">{tr('সাম্প্রতিক PDF Jobs','Recent PDF jobs')}</h3><button onClick={()=>setTab('history')} className="text-xs text-emerald-300">{tr('সব দেখুন','View all')}</button></div>{exportJobs.slice(0,4).length ? exportJobs.slice(0,4).map((job:any)=><div key={job.id} className="mt-3 flex items-center justify-between gap-3 border-t border-slate-800 pt-3"><div className="min-w-0"><div className="truncate text-sm text-slate-200">{job.candidate_name || 'Candidate'} · {job.template_name || 'Voter slip PDF'}</div><div className="text-xs text-slate-500">{job.total_slips} slips · {job.total_pages} pages · {job.print_mode}</div></div><button onClick={()=>window.api.openInFolder(job.output_path)} className="shrink-0 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300"><FolderOpen size={13}/></button></div>):<p className="mt-4 text-sm text-slate-500">{tr('এখনো কোনো PDF Export করা হয়নি।','No PDF exports yet.')}</p>}</div>
            </div>
          </div>
        )}

        {tab === 'import' && (
          <div className="space-y-5">
            <div className="rounded-2xl border border-emerald-500/20 bg-gradient-to-r from-slate-900 to-slate-900/70 p-5 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-2xl font-bold text-white">{tr("ভোটার PDF Import", "Import Voter PDF")}</h2>
                <p className="text-sm text-slate-400">{tr('উপজেলা → ইউনিয়ন → ওয়ার্ড → ভোট কেন্দ্র → ভোটার এলাকা → লিঙ্গ অনুযায়ী সেভ করুন', 'Save by upazila → union → ward → polling centre → voter area → gender')}</p>
              </div>
              <span className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full bg-slate-900 border border-slate-800 text-emerald-300">
                <Zap size={14} /> WAL + Memory-Bounded Import
              </span>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 md:p-6 grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
              <SuggestionInput tr={tr} label={tr('জেলা', 'District')} listId="district-options" value={district} options={geoOptions.district} onChange={setDistrict} placeholder={tr('জেলা নির্বাচন বা লিখুন', 'Choose or enter district')} />
              <SuggestionInput tr={tr} label={tr('উপজেলা', 'Upazila')} listId="upazila-options" value={upazila} options={geoOptions.upazila} onChange={setUpazila} placeholder={tr('উপজেলা নির্বাচন বা লিখুন', 'Choose or enter upazila')} />
              <SuggestionInput tr={tr} label={tr('ইউনিয়ন', 'Union')} listId="union-options" value={unionName} options={geoOptions.union} onChange={setUnionName} placeholder={tr('ইউনিয়ন নির্বাচন বা লিখুন', 'Choose or enter union')} />
              <SuggestionInput tr={tr} label={tr('ওয়ার্ড নম্বর', 'Ward No.')} listId="ward-options" value={ward} options={geoOptions.ward} onChange={value => setWard(toBengaliDigits(value))} placeholder={tr('ওয়ার্ড নির্বাচন বা লিখুন', 'Choose or enter ward')} />
              <SuggestionInput tr={tr} label={tr('ভোট কেন্দ্রের নাম', 'Polling Centre')} listId="center-options" value={pollingCenter} options={geoOptions.center} onChange={setPollingCenter} placeholder={tr('কেন্দ্র নির্বাচন বা লিখুন', 'Choose or enter polling centre')} />
              <SuggestionInput tr={tr} label={tr('ভোটার এলাকা', 'Voter Area')} listId="area-options" value={voterArea} options={geoOptions.area} onChange={setVoterArea} placeholder={tr('এলাকা নির্বাচন বা লিখুন', 'Choose or enter voter area')} />
              <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('লিঙ্গ নির্বাচন', 'Gender')}<select value={gender} onChange={e => setGender(e.target.value as any)} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                <option value="male">{tr('পুরুষ ভোটার', 'Male voters')}</option>
                <option value="female">{tr('মহিলা ভোটার', 'Female voters')}</option>
              </select></label>
              <div className="col-span-1 rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-xs text-emerald-200 flex items-center">PDF layout auto-detect · কলাম ও সারি স্বয়ংক্রিয় শনাক্ত</div>
              <div className="sm:col-span-2 xl:col-span-3 rounded-xl border border-sky-500/20 bg-sky-500/5 p-3 flex flex-wrap items-center gap-3">
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-semibold text-sky-200">{tr('ভোটার তালিকা সংরক্ষণের ড্রাইভ', 'Voter-list storage drive')}</div>
                  <div className="text-xs text-slate-400 truncate">{storageRoot || tr('ডিফল্ট সংরক্ষণ স্থান', 'Default storage location')}</div>
                </div>
                <button onClick={async () => { const folder = await window.api.pickFolder(); if (!folder) return; try { const saved = await window.api.rpc('set_storage_root', { storage_root: folder }); setStorageRoot(saved.storage_root); setStatus({ type: 'ok', text: tr('নতুন সংরক্ষণ ড্রাইভ সেট হয়েছে। পরবর্তী ইমপোর্ট এখানে সেভ হবে।', 'Storage drive saved. Future imports will be stored here.') }); } catch (e: any) { setStatus({ type: 'err', text: e.message }); } }} className="rounded-lg bg-sky-700 hover:bg-sky-600 px-3 py-2 text-xs font-semibold text-white">{tr('ড্রাইভ নির্বাচন', 'Choose drive')}</button>
              </div>
              <div className="sm:col-span-2 xl:col-span-3 rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-500/10 to-teal-500/5 p-4 space-y-3">
                <div className="flex items-center gap-2"><FolderOpen className="text-emerald-300" size={20}/><div><h3 className="font-semibold text-emerald-100">{tr('একসাথে সম্পূর্ণ ইউনিয়নের ভোটার PDF ফোল্ডার Import', 'Bulk import a complete union voter PDF folder')}</h3><p className="text-xs text-slate-400 mt-1">{tr('প্রতিটি PDF-এর প্রথম পাতা থেকে জেলা, উপজেলা, ইউনিয়ন, ওয়ার্ড ও লিঙ্গ শনাক্ত করে আলাদা সংরক্ষণ হবে।', 'District, upazila, union, ward and gender are detected from each PDF first page and saved separately.')}</p></div></div>
                <div className="flex flex-col sm:flex-row gap-2"><input value={bulkFolderPath} readOnly placeholder="ইউনিয়নের PDF ফোল্ডার নির্বাচন করুন..." className="min-w-0 flex-1 rounded-xl bg-slate-950 border border-slate-700 px-3 py-2.5 text-xs text-slate-300"/><button disabled={busy} onClick={async()=>{const p=await window.api.pickFolder();if(p)setBulkFolderPath(p);}} className="rounded-xl bg-slate-800 hover:bg-slate-700 px-4 py-2.5 text-sm">ফোল্ডার নির্বাচন</button><button disabled={busy || !bulkFolderPath} onClick={handleBulkFolderImport} className="rounded-xl bg-emerald-600 hover:bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-40">{busy?'প্রসেস হচ্ছে...':'সব PDF একসাথে Import'}</button></div>
                <p className="text-[11px] text-amber-200/80">{tr('নিরাপত্তা: জেলা/উপজেলা/ইউনিয়ন/ওয়ার্ড/লিঙ্গ প্রথম পাতা থেকে স্পষ্টভাবে শনাক্ত না হলে ফাইলটি ভুল জায়গায় সেভ না করে বাদ দেওয়া হবে। একই SHA-256 ফাইল দ্বিতীয়বার Import হবে না।', 'Safety: files are skipped if district, upazila, union, ward or gender cannot be identified clearly. Duplicate files are blocked by SHA-256.')}</p>
              </div>
              <div className="flex gap-2">
                <input value={pdfPath} readOnly placeholder="PDF ফাইল..." className="flex-1 rounded-xl bg-slate-950 border border-slate-800 px-3 py-2.5 text-sm text-slate-400 truncate" />
                <button onClick={async () => { const p = await window.api.pickPdf(); if (p) setPdfPath(p); }} className="px-3.5 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-sm">PDF</button>
              </div>
              <label className="sm:col-span-2 xl:col-span-3 flex items-center gap-2 text-xs text-slate-400">
                <input type="checkbox" checked={skipFirstPage} onChange={e => setSkipFirstPage(e.target.checked)} className="accent-emerald-500" />
                প্রথম পৃষ্ঠা কভার/নির্দেশনা হলে বাদ দিন
              </label>
              {previewLoading && <div className="sm:col-span-2 xl:col-span-3 text-xs text-emerald-300">মূল PDF থেকে নমুনা ভোটার ক্রপ তৈরি হচ্ছে...</div>}
              {cropSamples.length > 0 && (
                <div className="sm:col-span-2 xl:col-span-3 rounded-xl border border-emerald-500/20 bg-slate-950 p-4">
                  <div className="mb-3 flex items-center justify-between gap-3">
                    <div><div className="text-sm font-semibold text-emerald-300">{tr('নমুনা ভোটার ক্রপ', 'Sample voter crop')}</div><div className="text-xs text-slate-500">{tr('একজন ভোটারের পৃথক সীমানা দেখুন; পাশের ভোটারের তথ্য যুক্ত হবে না।', 'Preview one voter within its own bounds; neighbouring voter data is excluded.')}</div></div>
                    <Eye size={17} className="text-emerald-400" />
                  </div>
                  {cropSamples.slice(0, 1).map((sample: any) => <div key={`${sample.page}-${sample.serial}`} className="rounded-lg border border-slate-700 bg-white p-2"><div className="mb-1 text-[11px] font-semibold text-slate-700">{tr('ক্রমিক', 'Serial')} {sample.serial} · {tr('পৃষ্ঠা', 'Page')} {sample.page}</div><img src={sample.data_url} alt={`Voter ${sample.serial}`} className="max-h-48 w-full object-contain" /></div>)}
                </div>
              )}
              <div className="sm:col-span-2 xl:col-span-3 rounded-xl border border-emerald-500/15 bg-emerald-500/5 px-4 py-3 text-xs text-emerald-100">
                {tr('আগের সেভ করা মান টাইপ করে বাছুন, অথবা নতুন জেলা/এলাকা লিখুন। ইম্পোর্ট সফল হলে নতুন মানও পরেরবারের জন্য সেভ থাকবে।', 'Choose saved values by typing, or enter new locations. New values are saved for future imports.')}
              </div>
              <button disabled={busy || !canImport} onClick={handleImport} className="sm:col-span-2 xl:col-span-3 px-5 py-3 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 font-semibold text-sm text-white disabled:opacity-50">
                {busy ? tr('ইম্পোর্ট ও ক্রপ চলছে...', 'Importing and cropping...') : tr('এক ক্লিকে দ্রুত ইম্পোর্ট করুন', 'Import quickly')}
              </button>
              <label className="sm:col-span-2 xl:col-span-3 flex flex-col gap-2 text-xs text-slate-300">সম্পাদনার জন্য ইম্পোর্ট করা ভোটার তালিকা নির্বাচন করুন
                <select value={selImport || ''} onChange={e=>selectImport(Number(e.target.value))} className="rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm">
                  <option value="">তালিকা নির্বাচন করুন</option>
                  {imports.map((imp:any)=><option key={imp.id} value={imp.id}>{imp.district} / {imp.upazila} / {imp.union_name} / ওয়ার্ড {toBengaliDigits(imp.ward)} / {imp.polling_center || 'কেন্দ্র নেই'} / {imp.gender==='male'?'পুরুষ':'মহিলা'}</option>)}
                </select>
              </label>
              <button disabled={busy || !selImport} onClick={handleUpdateImportMetadata} className="sm:col-span-2 xl:col-span-3 px-4 py-2.5 rounded-xl border border-sky-500/30 bg-sky-500/10 text-sm font-semibold text-sky-200 hover:bg-sky-500/15 disabled:opacity-40">
                জেলা / উপজেলা / ইউনিয়ন / ওয়ার্ড / কেন্দ্র / লিঙ্গের পরিবর্তন সংরক্ষণ করুন
              </button>
            </div>

            <div className="flex items-center justify-between gap-4">
              <div className="relative flex-1 max-w-md">
                <Search size={16} className="absolute left-3.5 top-3 text-slate-400" />
                <input value={searchGeo} onChange={e => setSearchGeo(e.target.value)} placeholder={tr('PDF ফাইল, ইউনিয়ন, ওয়ার্ড, কেন্দ্র বা এলাকা খুঁজুন...', 'Search PDF, union, ward, centre or area...')} className="w-full rounded-xl bg-slate-900 border border-slate-800 pl-10 pr-4 py-2.5 text-sm outline-none focus:border-emerald-500" />
              </div>
              <div className="flex gap-1.5 bg-slate-900 p-1 rounded-xl border border-slate-800">
                {(['all', 'male', 'female'] as const).map(g => (
                  <button key={g} onClick={() => setFilterGender(g)} className={`px-3.5 py-1.5 rounded-lg text-xs font-medium ${filterGender === g ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400'}`}>
                    {g === 'all' ? tr('সব', 'All') : g === 'male' ? tr('পুরুষ', 'Male') : tr('মহিলা', 'Female')}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-2.5 rounded-2xl border border-slate-800 bg-slate-900/60 p-3">
              {[
                [tr('জেলা', 'District'), filterDistrict, setFilterDistrict, geoOptions.district],
                [tr('উপজেলা', 'Upazila'), filterUpazila, setFilterUpazila, geoOptions.upazila],
                [tr('ইউনিয়ন', 'Union'), filterUnion, setFilterUnion, geoOptions.union],
                [tr('ওয়ার্ড', 'Ward'), filterWard, setFilterWard, geoOptions.ward],
                [tr('ভোট কেন্দ্র', 'Polling centre'), filterCenter, setFilterCenter, geoOptions.center]
              ].map(([label, value, setter, options]: any) => (
                <label key={label} className="text-[11px] text-slate-400 flex flex-col gap-1.5">{label}
                  <select value={value} onChange={e => setter(e.target.value)} className="rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-2 text-xs text-slate-200">
                    <option value="">{tr('সব', 'All')}</option>
                    {options.map((option: string) => <option key={option} value={option}>{option}</option>)}
                  </select>
                </label>
              ))}
              <button onClick={() => { setFilterDistrict(''); setFilterUpazila(''); setFilterUnion(''); setFilterWard(''); setFilterCenter(''); setFilterGender('all'); setSearchGeo(''); }} className="mt-auto rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:border-emerald-500/50 hover:text-emerald-300">
                {tr('ফিল্টার রিসেট', 'Reset filters')}
              </button>
            </div>

            <div className="rounded-2xl border border-emerald-500/20 bg-slate-900/70 p-4 space-y-3">
              <div><h3 className="font-semibold text-white">{tr('ভোটার সিরিয়াল দিয়ে খুঁজুন','Find voter by serial')}</h3><p className="text-xs text-slate-400 mt-1">০১ / ০০১ / ০০০১ / ০০০০০০১—শুরুর শূন্য থাকুক বা না থাকুক, একই সিরিয়াল হিসেবে খোঁজা হবে।</p></div>
              <div className="flex flex-col sm:flex-row gap-2"><input value={serialQuery} onChange={e=>setSerialQuery(e.target.value)} onKeyDown={e=>e.key==='Enter'&&handleSerialSearch()} placeholder="যেমন: ০০০১" className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white"/><button disabled={serialSearching} onClick={handleSerialSearch} className="rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{serialSearching?'খোঁজা হচ্ছে...':'সিরিয়াল খুঁজুন'}</button></div>
              {serialResults.length>0 && <div className="space-y-2">{serialResults.map((r:any)=><div key={r.crop_id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/70 p-3"><div><div className="font-semibold text-emerald-300">{tr('সিরিয়াল', 'Serial')}: {toBengaliDigits(r.original_serial)} · {tr('পৃষ্ঠা', 'Page')} {toBengaliDigits(r.page_num)}</div><div className="mt-1 text-xs text-slate-300">{r.district} / {r.upazila} / {r.union_name} / ওয়ার্ড {toBengaliDigits(r.ward)} · {r.polling_center || 'কেন্দ্র উল্লেখ নেই'} · {r.gender==='male'?'পুরুষ':'মহিলা'}</div><div className="mt-1 text-[11px] text-slate-500">{r.file_name}</div></div><div className="flex gap-2"><button onClick={()=>handleSerialPreview(r.crop_id)} className="rounded-lg border border-emerald-500/30 px-3 py-2 text-xs text-emerald-300">{tr('ক্রপ দেখুন', 'View crop')}</button><button onClick={()=>window.api.openInFolder(r.source_path)} className="rounded-lg border border-sky-500/30 px-3 py-2 text-xs text-sky-300">{tr('মূল PDF', 'Source PDF')}</button></div></div>)}</div>}
              {serialPreview && <div className="rounded-xl border border-emerald-500/20 bg-white p-3"><div className="mb-2 text-xs font-semibold text-slate-700">সিরিয়াল {serialPreview.serial} · পৃষ্ঠা {serialPreview.page_num} · বর্ডার ছাড়া ভোটার ক্রপ</div><img src={serialPreview.data_url} alt={`Serial ${serialPreview.serial}`} className="mx-auto max-h-56 w-full object-contain"/></div>}
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 overflow-x-auto">
              <table className="min-w-[760px] w-full text-sm text-left">
                <thead className="bg-slate-900 text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="p-3.5">{tr('জেলা / উপজেলা', 'District / Upazila')}</th>
                    <th className="p-3.5">{tr('ইউনিয়ন / ওয়ার্ড', 'Union / Ward')}</th>
                    <th className="p-3.5">{tr('ভোট কেন্দ্র', 'Polling centre')}</th>
                    <th className="p-3.5">{tr('এলাকা', 'Area')}</th>
                    <th className="p-3.5">{tr('লিঙ্গ', 'Gender')}</th>
                    <th className="p-3.5">{tr('ক্রমিক যাচাই', 'Serial check')}</th>
                    <th className="p-3.5">{tr('স্লিপ', 'Slips')}</th>
                    <th className="p-3.5 text-right">{tr('ব্যবস্থাপনা', 'Actions')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {filteredImports.length > 0 && <button disabled={busy} onClick={() => bulkDelete('delete_imports', filteredImports.map((i: any) => i.id))} className="col-span-full justify-self-end rounded-lg border border-rose-500/50 px-3 py-2 text-xs text-rose-400">{`ফিল্টার করা ${filteredImports.length}টি তালিকা মুছুন`}</button>}
                  {filteredImports.map(imp => (
                    <tr key={imp.id} className="hover:bg-slate-800/30">
                      <td className="p-3.5">{imp.district} / {imp.upazila}</td>
                      <td className="p-3.5">{imp.union_name} — ওয়ার্ড {toBengaliDigits(imp.ward)}</td>
                      <td className="p-3.5 text-slate-200">{imp.polling_center || '—'}</td>
                      <td className="p-3.5 text-slate-300">{imp.voter_area}</td>
                      <td className="p-3.5">
                        <span className={`px-2.5 py-1 rounded-full text-xs ${imp.gender === 'male' ? 'bg-sky-500/15 text-sky-300' : 'bg-pink-500/15 text-pink-300'}`}>
                          {imp.gender === 'male' ? tr('পুরুষ', 'Male') : tr('মহিলা', 'Female')}
                        </span>
                      </td>
                      <td className="p-3.5 text-xs">
                        <div className="text-emerald-300">{imp.serial_verified_count || 0} {tr('যাচাইকৃত', 'verified')}</div>
                        <div className={imp.duplicate_serial_count ? 'text-rose-300' : 'text-slate-500'}>
                          {imp.duplicate_serial_count ? `${imp.duplicate_serial_count} ${tr('ডুপ্লিকেট', 'duplicates')}` : `${imp.serial_unverified_count || 0} ${tr('অযাচাইকৃত', 'unverified')}`}
                        </div>
                      </td>
                      <td className="p-3.5 font-semibold text-emerald-400">{imp.total_crops}</td>
                      <td className="p-3.5">
                        <div className="flex justify-end gap-2">
                          <button title={tr('মূল PDF ডাউনলোড', 'Download original PDF')} onClick={() => downloadImportPdf(imp)} className="rounded-lg border border-sky-500/20 bg-sky-500/10 p-2 text-sky-300 hover:border-sky-400/40"><Download size={15} /></button>
                          <button title={tr(tr('ভোটার তালিকা মুছুন', 'Delete voter list'), 'Delete voter list')} disabled={busy} onClick={() => deleteImport(imp)} className="rounded-lg border border-rose-500/20 bg-rose-500/10 p-2 text-rose-400 hover:border-rose-400/40"><Trash2 size={15} /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === 'locations' && (
          <div className="space-y-6">
            <div>
              <h2 className="text-2xl font-bold text-white">{tr('ভৌগোলিক ডাটাবেস', 'Geographic Database')}</h2>
              <p className="text-sm text-slate-400">{tr('জেলা → উপজেলা → ইউনিয়ন → ওয়ার্ড → ভোট কেন্দ্র → লিঙ্গ অনুযায়ী নির্বাচিত PDF দেখুন', 'Browse imported PDFs by district, upazila, union, ward, polling centre and gender')}</p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
              {[
                [tr('জেলা', 'District'), locationDistrict, setLocationDistrict, locationHierarchy.districts],
                [tr('উপজেলা', 'Upazila'), locationUpazila, setLocationUpazila, locationHierarchy.upazilas],
                [tr('ইউনিয়ন', 'Union'), locationUnion, setLocationUnion, locationHierarchy.unions],
                [tr('ওয়ার্ড', 'Ward'), locationWard, setLocationWard, locationHierarchy.wards],
                [tr('ভোট কেন্দ্র', 'Polling centre'), '', null, locationHierarchy.centers]
              ].map(([label, value, setter, options]: any) => (
                <label key={label} className="text-xs text-slate-300 flex flex-col gap-2">{label}
                  {setter ? (
                    <select value={value} onChange={e => { setter(e.target.value); if (label === tr('জেলা', 'District')) { setLocationUpazila(''); setLocationUnion(''); setLocationWard(''); } if (label === tr('উপজেলা', 'Upazila')) { setLocationUnion(''); setLocationWard(''); } if (label === tr('ইউনিয়ন', 'Union')) setLocationWard(''); }} className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2.5 text-sm">
                      <option value="">{tr('সব নির্বাচন', 'Select all')}</option>
                      {options.map((option: string) => <option key={option} value={option}>{option}</option>)}
                    </select>
                  ) : (
                    <div className="min-h-10 rounded-xl border border-slate-800 bg-slate-950 px-3 py-2.5 text-sm text-slate-400">{options.length ? options.join(', ') : '—'}</div>
                  )}
                </label>
              ))}
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
              {imports.filter(i =>
                (!locationDistrict || i.district === locationDistrict) &&
                (!locationUpazila || i.upazila === locationUpazila) &&
                (!locationUnion || i.union_name === locationUnion) &&
                (!locationWard || i.ward === locationWard)
              ).map(i => (
                <div key={i.id} className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                  <div className="text-sm font-semibold text-white">{i.district} → {i.upazila} → {i.union_name}</div>
                  <div className="mt-2 text-xs text-slate-400">{tr('ওয়ার্ড', 'Ward')} {toBengaliDigits(i.ward)} · {i.polling_center || '—'} · {i.voter_area}</div>
                  <div className="mt-3 flex items-center justify-between">
                    <span className={`rounded-full px-2 py-1 text-xs ${i.gender === 'male' ? 'bg-sky-500/15 text-sky-300' : 'bg-pink-500/15 text-pink-300'}`}>{i.gender === 'male' ? tr('পুরুষ', 'Male') : tr('মহিলা', 'Female')}</span>
                    <span className="text-xs text-emerald-400">{i.total_crops} {tr('স্লিপ', 'slips')}</span>
                  </div>
                  <button disabled={busy} onClick={() => deleteImport(i)} className="mt-3 flex items-center gap-1.5 text-xs text-rose-400 hover:text-rose-300"><Trash2 size={14} /> {tr('ইমপোর্ট মুছুন', 'Delete voter list')}</button>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === 'candidates' && (
          <div className="space-y-6">
            <div>
              <h2 className="text-2xl font-bold text-white">{tr("মাল্টি-ক্যান্ডিডেট প্রোফাইল", "Multi-Candidate Profiles")}</h2>
              <p className="text-xs text-emerald-300 mt-1">{tr('প্রার্থীর তথ্য সম্পাদনা ও পুনরায় সংরক্ষণ করা যাবে', 'Candidate information can be edited and saved again')}</p>
              <p className="text-sm text-slate-400">{tr('একবার সেভ করা তালিকা দিয়ে একাধিক প্রার্থীর স্লিপ তৈরি করুন', 'Create slips for multiple candidates using one saved voter list')}</p>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 md:p-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
              <label className="text-xs text-slate-300 flex flex-col gap-2">{tr("প্রার্থীর নাম", "Candidate Name")}<input value={candName} onChange={e => setCandName(e.target.value)} placeholder={tr("প্রার্থীর নাম লিখুন", "Enter candidate name")} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm" /></label>
              <label className="text-xs text-slate-300 flex flex-col gap-2">{tr("প্রার্থীর পরিচিতি / পদবী", "Candidate introduction / position")}<input value={candPos} onChange={e => setCandPos(e.target.value)} placeholder={tr("চেয়ারম্যান পদপ্রার্থী", "Candidate for chairman")} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm" /></label>
              <label className="text-xs text-slate-300 flex flex-col gap-2">{tr("নির্বাচনী প্রতীকের নাম", "Election symbol")}<input value={symbolName} onChange={e => setSymbolName(e.target.value)} placeholder={tr("প্রতীকের নাম লিখুন", "Enter symbol name")} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm" /></label>
              <label className="text-xs text-slate-300 flex flex-col gap-2">{tr("ভোট গ্রহণের তারিখ", "Election date")}<input type="date" value={electionDate} onChange={e => setElectionDate(e.target.value)} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm" /><span className="text-[11px] text-emerald-300">{electionDate ? formatBengaliDate(electionDate) : tr('তারিখ নির্বাচন করুন', 'Select date')}</span></label>
              <button onClick={async () => { const p = await window.api.pickImage(); if (p) setPhotoPath(p); }} className="px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 text-sm text-left truncate">{tr('প্রার্থীর ছবি নির্বাচন', 'Select candidate photo')}<br/><span className="text-xs text-emerald-300">{photoPath || tr('কোনো ছবি নির্বাচিত হয়নি', 'No photo selected')}</span></button>
              <button onClick={async () => { const p = await window.api.pickImage(); if (p) setSymbolPath(p); }} className="px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 text-sm text-left truncate">{tr('প্রতীকের ছবি নির্বাচন', 'Select symbol image')}<br/><span className="text-xs text-emerald-300">{symbolPath || tr('কোনো ছবি নির্বাচিত হয়নি', 'No image selected')}</span></button>
              <div className="sm:col-span-2 rounded-xl border border-slate-800 bg-slate-950 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-semibold text-white">{tr('আপলোড করা স্লিপ ডিজাইন', 'Uploaded slip design')}</div>
                    <div className="text-xs text-slate-400 mt-1">{tr('প্রতিটি Text Box মাউস দিয়ে নির্দিষ্ট স্থানে বসান। লেখা ওই বক্সের ভেতরে ১২ pt পর্যন্ত অটো-ফিট হবে; বক্স সরবে বা বড় হবে না এবং লেখা বাইরে যাবে না।', 'Position each text box exactly where required. Text auto-fits inside its fixed box; the box never moves or expands, and text never spills outside.')}</div>
                  </div>
                  <div className="flex gap-2">
                    <button onClick={async () => { const p = await window.api.pickImage(); if (p) setTemplatePath(p); }} className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-emerald-200">
                      {templatePath ? tr('স্লিপ ডিজাইন বদলান', 'Change slip design') : tr('স্লিপ ডিজাইন আপলোড', 'Upload slip design')}
                    </button>
                    <button onClick={() => { setTemplateLayout(DEFAULT_TEMPLATE_LAYOUT); setSelectedLayers([]); }} className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-300">{tr('অবস্থান রিসেট', 'Reset positions')}</button>
                  </div>
                </div>
                {templatePath && (
                  <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-800 bg-slate-900 p-3">
                    <span className="text-xs font-semibold text-slate-200">{tr(`মাউস দিয়ে নির্বাচন: ${selectedLayers.length}টি · Ctrl/Shift + Click দিয়ে একাধিক নির্বাচন`, `Mouse selection: ${selectedLayers.length} · Ctrl/Shift + click to select multiple`)}</span>
                    <button type="button" onClick={() => setSelectedLayers(Object.keys(DEFAULT_TEMPLATE_LAYOUT) as TemplateLayer[])} className="rounded-lg bg-emerald-600/20 px-3 py-2 text-xs text-emerald-200">{tr('সবগুলো নির্বাচন', 'Select all')}</button>
                    <button type="button" onClick={() => setSelectedLayers([])} className="rounded-lg bg-slate-800 px-3 py-2 text-xs text-slate-300">{tr('নির্বাচন বাতিল', 'Clear selection')}</button>
                    <button type="button" onClick={() => updateSelectedGeometry('scale', 1.05)} className="rounded-lg bg-slate-800 px-3 py-2 text-xs text-slate-200">{tr('সব নির্বাচিত ৫% বড়', 'Enlarge selection by 5%')}</button>
                    <button type="button" onClick={() => updateSelectedGeometry('scale', 0.95)} className="rounded-lg bg-slate-800 px-3 py-2 text-xs text-slate-200">{tr('সব নির্বাচিত ৫% ছোট', 'Shrink selection by 5%')}</button>
                    <button type="button" onClick={() => updateSelectedGeometry('horizontal', 1.05)} className="rounded-lg bg-slate-800 px-3 py-2 text-xs text-slate-200">{tr('ডানে-বামে ৫% লম্বা', 'Widen selection by 5%')}</button>
                    <button type="button" onClick={() => updateSelectedGeometry('horizontal', 0.95)} className="rounded-lg bg-slate-800 px-3 py-2 text-xs text-slate-200">{tr('ডানে-বামে ৫% ছোট', 'Narrow selection by 5%')}</button>
                  </div>
                )}
                {templatePath ? (
                  <div
                    ref={designRef}
                    className="relative mx-auto w-full max-w-3xl overflow-hidden rounded-lg border border-slate-600 bg-white touch-none select-none"
                    style={{ aspectRatio: designAspect, backgroundImage: `url("${localFileUrl(templatePath)}")`, backgroundPosition: 'center', backgroundSize: '100% 100%' }}
                    onPointerMove={handleDesignPointerMove}
                    onPointerUp={handleDesignPointerUp}
                    onPointerCancel={handleDesignPointerUp}
                  >
                    {([
                      ['center', 'ভোট কেন্দ্র'],
                      ['area', 'ভোটার এলাকা'],
                      ['date', 'ভোট গ্রহণের তারিখ'],
                      ['ward', 'ওয়ার্ড নং'],
                      ['voter', 'ভোটার তথ্য']
                    ] as [TemplateLayer, string][]).map(([layer, label]) => {
                      const box = templateLayout[layer];
                      return (
                        <div
                          key={layer}
                          onPointerDown={event => handleDesignPointerDown(event, layer)}
                          className={`absolute flex items-start justify-start overflow-hidden border-2 border-dashed text-left px-1 py-0.5 text-[clamp(7px,1.3vw,13px)] leading-tight cursor-move ${
                            selectedLayers.includes(layer) ? 'border-amber-500 bg-amber-100/90 text-slate-950 ring-2 ring-amber-400' : (layer === 'voter' ? 'border-sky-500 bg-white/80 text-slate-900' : 'border-emerald-600 bg-white/85 text-emerald-950')
                          }`}
                          style={{ left: `${box.x}%`, top: `${box.y}%`, width: `${box.w}%`, height: `${box.h}%`, fontSize: 'min(12pt, 1.5vw)' }}
                        >
                          {layer === 'voter' ? <span className="whitespace-pre-line">{"০০০১  নাম: ভোটারের নাম\nপিতা: ...  ঠিকানা: ..."}</span> : label}
                        </div>
                      );
                    })}
                    {selectedGroupBounds && selectedLayers.length > 0 && (
                      <div className="absolute z-30 border-2 border-amber-500 pointer-events-none" style={{ left: `${selectedGroupBounds.x}%`, top: `${selectedGroupBounds.y}%`, width: `${selectedGroupBounds.w}%`, height: `${selectedGroupBounds.h}%` }}>
                        <div className="absolute -top-7 left-0 rounded bg-amber-500 px-2 py-1 text-[10px] font-bold text-slate-950 whitespace-nowrap">{selectedLayers.length}টি লেয়ার · Group Resize</div>
                        {(['nw','n','ne','e','se','s','sw','w'] as const).map(handle => {
                          const positions: Record<typeof handle, React.CSSProperties> = {
                            nw: { left: -5, top: -5, cursor: 'nwse-resize' }, n: { left: '50%', top: -5, transform: 'translateX(-50%)', cursor: 'ns-resize' },
                            ne: { right: -5, top: -5, cursor: 'nesw-resize' }, e: { right: -5, top: '50%', transform: 'translateY(-50%)', cursor: 'ew-resize' },
                            se: { right: -5, bottom: -5, cursor: 'nwse-resize' }, s: { left: '50%', bottom: -5, transform: 'translateX(-50%)', cursor: 'ns-resize' },
                            sw: { left: -5, bottom: -5, cursor: 'nesw-resize' }, w: { left: -5, top: '50%', transform: 'translateY(-50%)', cursor: 'ew-resize' }
                          };
                          return <button key={handle} type="button" aria-label={`Group resize ${handle}`} onPointerDown={event => handleGroupResizePointerDown(event, handle)} className="absolute pointer-events-auto h-3 w-3 rounded-sm border-2 border-white bg-amber-600 shadow" style={positions[handle]} />;
                        })}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="rounded-lg border border-dashed border-slate-700 px-4 py-8 text-center text-xs text-slate-500">
                    স্লিপ ডিজাইন আপলোড করলে এখানে টেনে-সরানোর ডিজাইনার দেখা যাবে। Ctrl/Shift + Click দিয়ে একাধিক লেয়ার নির্বাচন করুন; চারপাশের Handle টেনে একসঙ্গে Resize করুন।
                  </div>
                )}
                {templatePath && (
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    {([
                      ['center', tr('ভোট কেন্দ্র', 'Polling centre')],
                      ['area', tr('ভোটার এলাকা', 'Voter area')],
                      ['date', tr('ভোট গ্রহণের তারিখ', 'Election date')],
                      ['ward', tr('ওয়ার্ড নং', 'Ward no')],
                      ['voter', tr('ভোটার তথ্য', 'Voter information')]
                    ] as [TemplateLayer, string][]).map(([layer, label]) => {
                      const box = templateLayout[layer];
                      const update = (field: 'w' | 'h', value: number) => setTemplateLayout(prev => ({
                        ...prev,
                        [layer]: {
                          ...prev[layer],
                          [field]: Math.max(1, Math.min(field === 'w' ? 100 - prev[layer].x : 100 - prev[layer].y, value))
                        }
                      }));
                      return (
                        <div key={layer} className="rounded-lg border border-slate-800 bg-slate-900 p-2">
                          <div className="mb-2 text-[11px] text-slate-300">{label}</div>
                          <div className="grid grid-cols-2 gap-2">
                            <label className="text-[10px] text-slate-500">{tr('প্রস্থ', 'Width')}
                              <input type="number" min={1} max={100} value={Math.round(box.w)} onChange={e => update('w', Number(e.target.value))} className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-200" />
                            </label>
                            <label className="text-[10px] text-slate-500">{tr('উচ্চতা', 'Height')}
                              <input type="number" min={1} max={100} value={Math.round(box.h)} onChange={e => update('h', Number(e.target.value))} className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-200" />
                            </label>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
              <div className="sm:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
<label className="text-xs text-slate-300">স্লিপের ডিজাইন (ছবি আপলোড না করলে)<select className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white" value={designStyle} onChange={e => setDesignStyle(e.target.value)}><option value="style:bw">সাদা-কালো পোস্টার</option><option value="style:classic">নীল ক্লাসিক</option></select></label>
<label className="text-xs text-slate-300">তৃতীয় লাইন (যেমন: নির্বাচনে ৯নং ওয়ার্ডের)<input className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white" value={electionTitle} onChange={e => setElectionTitle(e.target.value)} /></label>
<label className="text-xs text-slate-300">ইউনিয়ন (যেমন: ৬নং কেরোয়া ইউনিয়ন পরিষদ)<input className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white" value={areaName} onChange={e => setAreaName(e.target.value)} /></label>
<label className="text-xs text-slate-300">সবার উপরের লেখা<input className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white" value={sloganTop} onChange={e => setSloganTop(e.target.value)} /></label>
<label className="text-xs text-slate-300">মনোনয়ন (ক্লাসিক ডিজাইন)<input className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white" value={partyLine} onChange={e => setPartyLine(e.target.value)} /></label>
<label className="text-xs text-slate-300">প্রচারে / মুদ্রণে<input className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white" value={printerCredit} onChange={e => setPrinterCredit(e.target.value)} /></label>
</div>
<button onClick={handleSaveCandidate} className="sm:col-span-2 px-4 py-3 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 font-semibold text-sm text-white">{editingCandidateId ? tr('পরিবর্তন সংরক্ষণ করুন', 'Save changes') : tr('প্রার্থী সেভ করুন', 'Save candidate')}</button>
              {editingCandidateId && <button onClick={() => { setEditingCandidateId(null); setCandName(''); setCandPos(''); setSymbolName(''); setSloganTop(''); setElectionDate(''); setPhotoPath(''); setSymbolPath(''); setTemplatePath(''); setElectionTitle('আসন্ন ইউনিয়ন পরিষদ নির্বাচনে'); setAreaName(''); setPartyLine('স্বতন্ত্র / দলীয় মনোনীত'); setSymbolSlogan('মার্কায় ভোট দিন'); setPrinterCredit(''); setTemplateLayout(DEFAULT_TEMPLATE_LAYOUT); }} className="sm:col-span-2 text-xs text-slate-400 hover:text-white">সম্পাদনা বাতিল</button>}
            </div>

            <div className="space-y-3">
              <div className="relative max-w-md">
                <Search size={15} className="absolute left-3 top-2.5 text-slate-500" />
                <input value={candidateSearch} onChange={e => setCandidateSearch(e.target.value)} placeholder={tr('প্রার্থী বা প্রতীক খুঁজুন...', 'Search candidate or symbol...')} className="w-full rounded-xl border border-slate-800 bg-slate-900 py-2 pl-9 pr-3 text-sm text-slate-200 outline-none focus:border-emerald-500" />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
                {candidates.filter(c => `${c.name} ${c.position} ${c.symbol_name}`.toLowerCase().includes(candidateSearch.trim().toLowerCase())).map(c => (
                  <div key={c.id} className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 hover:border-emerald-500/30 transition-colors">
                    <div className="flex items-start gap-3">
                      {c.photo_path ? (
                        <img src={localFileUrl(c.photo_path)} alt={c.name} className="h-14 w-14 shrink-0 rounded-xl object-cover border border-slate-700" />
                      ) : (
                        <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl border border-slate-700 bg-slate-800 text-xl font-bold text-emerald-300">{c.name?.[0] || '?'}</div>
                      )}
                      <div className="min-w-0 flex-1">
                        <div className="truncate font-semibold text-white">{c.name}</div>
                        <div className="mt-1 truncate text-xs text-slate-400">{c.position || tr('পদবী উল্লেখ নেই', 'Position not set')}</div>
                        <div className="mt-2 inline-flex rounded-full border border-emerald-500/20 bg-emerald-500/10 px-2 py-1 text-xs text-emerald-300">{c.symbol_name || tr('প্রতীক নেই', 'No symbol')}</div>
                      </div>
                    </div>
                    <div className="mt-4 flex justify-end gap-2">
                      <button onClick={() => startEditCandidate(c)} className="flex items-center gap-1.5 rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300 hover:border-emerald-400/40"><Edit3 size={14} /> {tr('সম্পাদনা', 'Edit')}</button>
                      <button onClick={async () => { if (!window.confirm(tr(`${c.name} প্রার্থী প্রোফাইল ডিলেট করবেন?`, `Delete candidate profile ${c.name}?`))) return; await window.api.rpc('delete_candidate', { id: c.id }); await loadAll(); }} className="flex items-center gap-1.5 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-2 text-xs text-rose-400 hover:border-rose-400/40"><Trash2 size={14} /> {tr('ডিলেট', 'Delete')}</button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === 'generate' && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-2xl font-bold text-white">{tr("সিঙ্গেল ও ব্যাচ PDF জেনারেটর", "Single & Batch PDF Generator")}</h2>
                <p className="text-sm text-slate-400">{tr('একটি তালিকা অথবা একাধিক ওয়ার্ড/কেন্দ্র একসাথে সিলেক্ট করে ব্যাচ PDF তৈরি করুন', 'Select one list or multiple wards/centres to generate batch PDFs.')}</p>
              </div>
              <span className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-300">
                <Grid2X2 size={14} /> {perPage}-Up Auto Grid
              </span>
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
              <div className="xl:col-span-2 rounded-2xl border border-slate-800 bg-slate-900/60 p-4 md:p-6 grid grid-cols-1 md:grid-cols-2 gap-4">
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('ভোটার তালিকা নির্বাচন', 'Select voter list')}<select value={selImport} onChange={e => selectImport(Number(e.target.value))} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                  <option value={0}>{tr('সিঙ্গেল তালিকা নির্বাচন করুন...', 'Select a voter list...')}</option>
                  {imports.map(i => <option key={i.id} value={i.id}>{i.district} / {i.upazila} / {i.union_name} - ওয়ার্ড {toBengaliDigits(i.ward)} ({i.polling_center || i.voter_area}) [{i.gender === 'male' ? tr('পুরুষ', 'Male') : tr('মহিলা', 'Female')}]</option>)}
                </select></label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('প্রার্থী নির্বাচন', 'Select candidate')}<select value={selCandidate} onChange={e => setSelCandidate(Number(e.target.value))} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                  <option value={0}>{tr('প্রার্থী নির্বাচন করুন...', 'Select a candidate...')}</option>
                  {candidates.map(c => <option key={c.id} value={c.id}>{c.name} ({c.symbol_name})</option>)}
                </select></label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('প্রতি পৃষ্ঠায় স্লিপ সংখ্যা', 'Slips per page')}<select value={perPage} onChange={e => setPerPage(Number(e.target.value))} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                  {[1, 2, 4, 6, 8, 10].map(n => <option key={n} value={n}>{tr(`প্রতি পেজে ${n}টি স্লিপ (অটো অ্যাডজাস্ট)`, `${n} slips per page (auto-fit)`)}</option>)}
                </select></label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('প্রিন্ট অর্ডার / কাটিং মোড', 'Print order / cutting mode')}<select value={printMode} onChange={e => setPrintMode(e.target.value as 'normal' | 'cut_stack')} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                  <option value="normal">{tr('Normal / Row-wise', 'Normal / Row-wise')}</option>
                  <option value="cut_stack">{tr('Cut & Stack / Bundle-wise', 'Cut & Stack / Bundle-wise')}</option>
                </select></label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('পেপার সাইজ', 'Paper Size')}<select value={pageSize} onChange={e => setPageSize(e.target.value)} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                  <option value="A4">{tr('A4 পেজ', 'A4')}</option>
                  <option value="LEGAL">{tr('Legal পেজ', 'Legal')}</option>
                  <option value="LETTER">{tr('Letter পেজ', 'Letter')}</option>
                </select></label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('পেজ অভিমুখ', 'Page Orientation')}<select value={orientation} onChange={e => setOrientation(e.target.value as any)} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                  <option value="auto">{tr('স্বয়ংক্রিয় (টেমপ্লেট অনুযায়ী)', 'Auto (template-based)')}</option>
                  <option value="portrait">{tr('পোর্ট্রেট', 'Portrait')}</option>
                  <option value="landscape">{tr('ল্যান্ডস্কেপ', 'Landscape')}</option>
                </select></label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('পৃষ্ঠার মার্জিন (mm)', 'Page margin (mm)')}<input type="number" min={0} max={25} step={0.5} value={marginMm} onChange={e=>setMarginMm(Math.max(0,Math.min(25,Number(e.target.value))))} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm" /></label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('স্লিপের মধ্যবর্তী ফাঁকা (mm)', 'Gap between slips (mm)')}<input type="number" min={0} max={15} step={0.5} value={gapMm} onChange={e=>setGapMm(Math.max(0,Math.min(15,Number(e.target.value))))} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm" /></label>
                <SuggestionInput tr={tr} label={tr('ভোট কেন্দ্র (সিঙ্গেল PDF)', 'Polling centre (single PDF)')} listId="center-options" value={centerOverride} options={geoOptions.center} onChange={setCenterOverride} placeholder={tr('কেন্দ্র নির্বাচন বা লিখুন', 'Choose or enter polling centre')} />
                <SuggestionInput tr={tr} label={tr('ভোটার এলাকা (সিঙ্গেল PDF)', 'Voter area (single PDF)')} listId="area-options" value={areaOverride} options={geoOptions.area} onChange={setAreaOverride} placeholder={tr('এলাকা নির্বাচন বা লিখুন', 'Choose or enter voter area')} />
                <SuggestionInput tr={tr} label={tr('ওয়ার্ড নং (সিঙ্গেল PDF)', 'Ward no (single PDF)')} listId="ward-options" value={wardOverride} options={geoOptions.ward} onChange={value => setWardOverride(toBengaliDigits(value))} placeholder={tr('ওয়ার্ড নির্বাচন বা লিখুন', 'Choose or enter ward')} />
                <div className="md:col-span-2 rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-3.5 py-3 text-xs text-emerald-200">
                  সিঙ্গেল PDF-তে কেন্দ্র, ভোটার এলাকা ও ওয়ার্ড সম্পাদনা করা যাবে। ব্যাচ PDF-তে প্রতিটি তালিকার নিজস্ব সংরক্ষিত তথ্য ব্যবহার হবে।
                </div>

                <button disabled={busy} onClick={handleGenerate} className="px-4 py-3 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 font-bold text-sm text-white disabled:opacity-50">
                  {tr('সিঙ্গেল PDF তৈরি করুন', 'Create single PDF')}
                </button>
                <button disabled={busy || !batchScopedIds.length || !selCandidate} onClick={handleBatchGenerate} className="px-4 py-3 rounded-xl bg-amber-600 hover:bg-amber-500 font-bold text-sm text-white disabled:opacity-50">
                  {tr(`ব্যাচ PDF (${batchScopedIds.length}টি সিলেক্টেড)`, `Batch PDF (${batchScopedIds.length} selected)`)}
                </button>
              </div>

              <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 flex flex-col justify-between">
                <div>
                  <div className="text-xs font-semibold text-emerald-400 uppercase tracking-wider mb-3">লাইভ পেজ ও স্লিপ প্রিভিউ</div>
                  <div
                    style={{
                      padding: `${Math.max(2, marginMm / 2)}px`,
                      gap: `${Math.max(1, gapMm / 2)}px`,
                      aspectRatio: `${previewGrid.pageW} / ${previewGrid.pageH}`,
                      gridTemplateColumns: `repeat(${previewGrid.cols}, minmax(0, 1fr))`,
                      gridTemplateRows: `repeat(${previewGrid.rows}, minmax(0, 1fr))`
                    }}
                    className="w-full rounded-xl bg-slate-950 border border-slate-800 grid"
                  >
                    {Array.from({ length: perPage }).map((_, i) => (
                      <div key={i} className="rounded-md border border-emerald-500/30 bg-emerald-500/10" />
                    ))}
                  </div>
                  {selectedCandObj?.template_path ? (
                    <div
                      className="relative mt-3 w-full overflow-hidden rounded-lg border border-slate-700 bg-white"
                      style={{
                        aspectRatio: selectedTemplateAspect || 1.5,
                        backgroundImage: `url("${localFileUrl(selectedCandObj.template_path)}")`,
                        backgroundPosition: 'center',
                        backgroundSize: '100% 100%'
                      }}
                    >
                      {([
                        ['center', `ভোট কেন্দ্র: ${centerOverride || '—'}`],
                        ['area', `ভোটার এলাকা: ${areaOverride || '—'}`],
                        ['date', `ভোট গ্রহণের তারিখ: ${formatBengaliDate(selectedCandObj?.election_date || '') || '—'}`],
                        ['ward', `ওয়ার্ড নং: ${wardOverride || '—'}`],
                        ['voter', '০০০১  নাম: ভোটারের নাম\nপিতা: ...']
                      ] as [TemplateLayer, string][]).map(([layer, text]) => {
                        const box = selectedTemplateLayout[layer];
                        return (
                          <div key={layer} className={`absolute overflow-hidden border border-dashed border-emerald-600 bg-white/80 leading-tight text-left text-slate-900 px-1 py-0.5 ${layer === 'voter' ? 'whitespace-pre-line' : ''}`} style={{ left: `${box.x}%`, top: `${box.y}%`, width: `${box.w}%`, height: `${box.h}%`, fontSize: 'min(12pt, 1.5vw)' }}>
                            {text}
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="mt-3 rounded-lg bg-white text-slate-900 border border-slate-700 p-3 min-h-28">
                      <div className="text-[9px] text-slate-500 border-b border-slate-200 pb-1">ভোটার স্লিপ নমুনা · লাইভ প্রিভিউ</div>
                      <div className="font-bold text-sm mt-2">{selectedCandObj?.name || tr('প্রার্থীর নাম', 'Candidate name')}</div>
                      <div className="text-[10px]">{selectedCandObj?.position || tr('পদবী', 'Position')} · {selectedCandObj?.symbol_name || tr('নির্বাচনী প্রতীক', 'Election symbol')}</div>
                      <div className="border-t border-slate-200 mt-2 pt-1 text-[9px]">{selectedImpObj ? `${selectedImpObj.district} / ${selectedImpObj.upazila} / ${selectedImpObj.union_name} · ওয়ার্ড ${toBengaliDigits(selectedImpObj.ward)}` : 'জেলা / উপজেলা / ইউনিয়ন / ওয়ার্ড'}</div>
                      <div className="text-[9px]">{tr('ভোট কেন্দ্র', 'Polling centre')}: {centerOverride || '—'}</div>
                      <div className="text-[9px]">{tr('ভোটার এলাকা', 'Voter area')}: {areaOverride || '—'}</div>
                      <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 text-[9px] text-left"><div className="min-w-0">{tr('ভোট গ্রহণের তারিখ', 'Election date')}: {selectedCandObj?.election_date ? formatBengaliDate(selectedCandObj.election_date) : '—'}</div><div className="whitespace-nowrap">{tr('ওয়ার্ড নং', 'Ward no.')}: {toBengaliDigits(wardOverride) || '—'}</div></div>
                      <div className="mt-2 border border-dashed border-slate-400 p-2 text-[9px]">মূল ভোটার তথ্যের ক্রপ এই অংশে থাকবে</div>
                    </div>
                  )}
                </div>
                <div className="mt-4 text-xs text-slate-400 space-y-1">
                  <div>{tr('প্রার্থী', 'Candidate')}: <span className="text-slate-200">{selectedCandObj?.name || '—'}</span></div>
                  <div>{tr('তালিকা', 'List')}: <span className="text-slate-200">{selectedImpObj ? `${selectedImpObj.district} / ${selectedImpObj.upazila} / ${selectedImpObj.union_name} W${toBengaliDigits(selectedImpObj.ward)}` : '—'}</span></div>
                </div>
              </div>
            </div>

            {/* Multi-select Batch Queue */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                <div className="text-sm font-semibold text-white">ব্যাচ এক্সপোর্টের জন্য এলাকা অনুযায়ী তালিকা নির্বাচন করুন</div>
                <div className="flex gap-2 text-xs"><button onClick={() => setBatchIds(prev=>[...new Set([...prev,...batchScopedImports.map(i=>i.id)])])} className="text-emerald-400 hover:underline">দেখানো সব সিলেক্ট</button><button onClick={() => setBatchIds(prev=>prev.filter(id=>!batchScopedImports.some(i=>i.id===id)))} className="text-slate-400 hover:underline">দেখানো বাদ</button></div>
              </div>
              <GeoScopeFilter imports={imports} value={batchScope} onChange={setBatchScope} tr={tr}/>
              <div className="mb-2 text-xs text-slate-400">{batchScopedImports.length}টি তালিকা পাওয়া গেছে · {batchScopedIds.length}টি নির্বাচিত</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-2.5 max-h-52 overflow-y-auto">
                {batchScopedImports.map(imp => {
                  const checked = batchIds.includes(imp.id);
                  return (
                    <button
                      key={imp.id}
                      onClick={() => toggleBatch(imp.id)}
                      className={`flex items-center gap-2.5 p-2.5 rounded-xl border text-left text-xs transition ${
                        checked ? 'bg-amber-500/15 border-amber-500/40 text-amber-200' : 'bg-slate-950 border-slate-800 text-slate-300'
                      }`}
                    >
                      {checked ? <CheckSquare size={15} className="text-amber-400 shrink-0" /> : <Square size={15} className="text-slate-500 shrink-0" />}
                      <span className="truncate">{imp.district} / {imp.upazila} / {imp.union_name} · W{toBengaliDigits(imp.ward)} · {imp.polling_center || imp.voter_area} ({imp.gender === 'male' ? tr('পুরুষ', 'Male') : tr('মহিলা', 'Female')})</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}
        {tab === 'houseword' && <HouseWordExport imports={imports} tr={tr} setStatus={setStatus} busy={busy} setBusy={setBusy} />}

        {tab === 'history' && (
          <div className="space-y-5"><div><h2 className="text-2xl font-bold text-white">History & Jobs</h2><p className="mt-1 text-sm text-slate-400">{tr('সাম্প্রতিক PDF তৈরি, খোলা ও মুছে ফেলার ইতিহাস।','Recent PDF jobs, open and delete history.')}</p></div>
            {exportJobs.length > 0 && <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-slate-300"><label className="flex items-center gap-2"><input type="checkbox" checked={pickedJobs.length === exportJobs.length} onChange={e => setPickedJobs(e.target.checked ? exportJobs.map((j: any) => j.id) : [])} />সব নির্বাচন</label><button disabled={busy || !pickedJobs.length} onClick={() => bulkDelete('delete_export_jobs', pickedJobs)} className="rounded-lg border border-rose-500/50 px-3 py-2 text-xs text-rose-400">{`নির্বাচিত ${pickedJobs.length}টি মুছুন`}</button></div>}
            <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/60">{exportJobs.length ? exportJobs.map((job:any)=><div key={job.id} className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 p-4 last:border-0"><input type="checkbox" aria-label="নির্বাচন" checked={pickedJobs.includes(job.id)} onChange={() => setPickedJobs(p => p.includes(job.id) ? p.filter(x => x !== job.id) : [...p, job.id])} /><div className="min-w-0 flex-1"><div className="font-semibold text-white">{job.candidate_name || 'Candidate'} · {job.template_name || 'Voter slip PDF'}</div><div className="mt-1 text-xs text-slate-400">{job.total_slips} {tr('স্লিপ','slips')} · {job.total_pages} {tr('পৃষ্ঠা','pages')} · {job.print_mode === 'cut_stack' ? 'Cut & Stack' : 'Normal'} · {job.created_at}</div><div className="mt-1 max-w-2xl truncate text-[10px] text-slate-500">{job.output_path}</div></div><div className="flex gap-2"><button onClick={()=>window.api.openInFolder(job.output_path)} className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-emerald-300"><FolderOpen size={14} className="mr-1 inline"/>{tr('ফাইল খুলুন','Show file')}</button><button onClick={()=>handleDeleteExportJob(job)} className="rounded-lg border border-rose-500/30 px-3 py-2 text-xs text-rose-300"><Trash2 size={14} className="mr-1 inline"/>মুছুন</button></div></div>):<div className="p-8 text-center text-sm text-slate-500">{tr('এখনো কোনো Export History নেই।','No export history yet.')}</div>}</div>
          </div>
        )}

        {tab === 'settings' && (
          <div className="max-w-5xl space-y-6">
            <div>
              <h2 className="text-2xl font-bold text-white">{tr('সেটিংস ও ব্যাকআপ', 'Settings & Backup')}</h2>
              <p className="text-sm text-slate-400">{tr('বাংলা ফন্ট, PDF মান ও পৃষ্ঠার ডিফল্ট বিন্যাস নিয়ন্ত্রণ করুন।', 'Configure Bengali font, PDF quality and default page layout.')}</p>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
              <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4 space-y-2">
                <div className="text-sm font-semibold text-emerald-300">{tr('PDF ফন্ট', 'PDF Font')}</div>
                <div className="text-sm text-slate-200">{pdfFontName} · TTF / OTF</div>
                <label className="mt-2 flex max-w-sm flex-col gap-1.5 text-xs text-slate-300">{tr('PDF-এর বিল্ট-ইন বাংলা ফন্ট','Built-in Bengali PDF font')}
                  <select value={pdfFontPreset} onChange={e=>handleBuiltinFont(e.target.value as any)} className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2.5 text-sm"><option value="hind">Hind Siliguri</option><option value="noto_sans">Noto Sans Bengali</option><option value="noto_serif">Noto Serif Bengali</option><option value="baloo">Baloo Da 2</option><option value="tiro">Tiro Bangla</option><option value="kalpurush">Kalpurush</option></select>
                </label>
                <div className="text-xs text-slate-400">{tr('বাংলা যুক্তাক্ষরসহ সঠিক ফলাফলের জন্য বাংলা Glyph ও OpenType shaping সমর্থিত ফন্ট বেছে নিন। নির্বাচিত ফন্ট PDF তৈরির সময় Embed/Render হবে।', 'Choose a font with Bengali glyph coverage and OpenType shaping for correct conjuncts. The selected font is used when generating PDFs.')}</div>
                <button onClick={handleSelectPdfFont} className="rounded-lg bg-emerald-700 hover:bg-emerald-600 px-3 py-2 text-xs font-semibold text-white">{tr('TTF / OTF ফন্ট নির্বাচন', 'Choose TTF / OTF font')}</button>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 flex items-center justify-between gap-3">
                <div><div className="text-sm font-semibold text-slate-100">{tr('UI ফন্ট', 'UI font')}</div><div className="text-xs text-slate-400">{tr('অ্যাপের বাংলা লেখার ফন্ট বেছে নিন','Choose the Bengali typeface used in the app')}</div></div>
                <select value={uiFontPreset} onChange={e=>setUiFontPreset(e.target.value as any)} className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200"><option value="hind">Hind Siliguri</option><option value="noto">Noto Sans Bengali</option><option value="serif">Noto Serif Bengali</option><option value="baloo">Baloo Da 2</option><option value="tiro">Tiro Bangla</option><option value="kalpurush">Kalpurush</option><option value="system">System Bengali</option></select>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 flex items-center justify-between gap-3">
                <div><div className="text-sm font-semibold text-slate-100">{tr('অ্যাপের থিম', 'App appearance')}</div><div className="text-xs text-slate-400">{tr('Light অথবা Dark Mode নির্বাচন করুন', 'Choose Light or Dark Mode')}</div></div>
                <button onClick={() => setThemeMode(themeMode === 'dark' ? 'light' : 'dark')} className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-semibold text-slate-200">{themeMode === 'dark' ? '☀ Light Mode' : '☾ Dark Mode'}</button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('PDF মান', 'PDF quality')}
                  <select value={qualityDpi} onChange={e => setQualityDpi(Number(e.target.value))} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                    {[75, 100, 150, 200, 300].map(dpi => (
                      <option key={dpi} value={dpi}>
                        {dpi} DPI{dpi === 75 ? ' · দ্রুততম' : dpi === 100 ? ' · দ্রুত / ডিফল্ট' : dpi === 150 ? ' · প্রিন্টের জন্য প্রস্তাবিত' : dpi === 300 ? ' · সর্বোচ্চ বিস্তারিত' : ''}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('ডিফল্ট পৃষ্ঠা সাইজ', 'Default page size')}
                  <select value={pageSize} onChange={e => setPageSize(e.target.value)} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                    <option value="A4">A4</option><option value="LEGAL">Legal</option><option value="LETTER">Letter</option>
                  </select>
                </label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('ডিফল্ট পৃষ্ঠা অভিমুখ', 'Default orientation')}
                  <select value={orientation} onChange={e => setOrientation(e.target.value as 'auto' | 'portrait' | 'landscape')} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                    <option value="auto">{tr('স্বয়ংক্রিয়', 'Auto')}</option><option value="portrait">{tr('পোর্ট্রেট', 'Portrait')}</option><option value="landscape">{tr('ল্যান্ডস্কেপ', 'Landscape')}</option>
                  </select>
                </label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('প্রতি পৃষ্ঠায় ডিফল্ট স্লিপ', 'Default slips per page')}
                  <select value={perPage} onChange={e => setPerPage(Number(e.target.value))} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                    {[1, 2, 4, 6, 8, 10].map(count => <option key={count} value={count}>{count}</option>)}
                  </select>
                </label>
                <label className="text-xs text-slate-300 flex flex-col gap-2">{tr('ডিফল্ট প্রিন্ট অর্ডার', 'Default print order')}
                  <select value={printMode} onChange={e => setPrintMode(e.target.value as 'normal' | 'cut_stack')} className="rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm">
                    <option value="normal">{tr('Normal / Row-wise', 'Normal / Row-wise')}</option>
                    <option value="cut_stack">{tr('Cut & Stack / Bundle-wise', 'Cut & Stack / Bundle-wise')}</option>
                  </select>
                </label>
              </div>
              <p className="text-xs text-slate-400">{tr('দ্রুত কাজের জন্য ১০০ DPI ডিফল্ট। পরিষ্কার প্রিন্টের জন্য ১৫০ DPI বেছে নিন; ২০০–৩০০ DPI-তে সময় ও মেমোরি বেশি লাগবে।', '100 DPI is the fast default. Choose 150 DPI for clearer printing; 200–300 DPI uses more time and memory.')}</p>
              <button onClick={handleSaveSettings} className="rounded-xl bg-emerald-700 hover:bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white">{tr('সেটিংস সংরক্ষণ', 'Save settings')}</button>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
              <div className="mb-2 text-sm font-semibold text-white">{tr('ডাটাবেস ব্যাকআপ ও Restore', 'Database backup & restore')}</div>
              <p className="mb-4 text-xs text-slate-400">{tr('ব্যাকআপে ভোটার তালিকা, ক্রমিক, প্রার্থী ও সেটিংস থাকবে। মূল PDF ফাইলগুলো তাদের সংরক্ষণ ফোল্ডারে আলাদাভাবে ব্যাকআপ করুন।', 'The backup includes voter lists, serials, candidates and settings. Back up original PDFs in their storage folder separately.')}</p>
              <div className="flex flex-wrap gap-3">
                <button onClick={handleDatabaseBackup} className="rounded-xl border border-sky-500/30 bg-sky-500/10 px-4 py-2.5 text-sm text-sky-200 hover:bg-sky-500/20">{tr('ব্যাকআপ তৈরি করুন', 'Create backup')}</button>
                <button onClick={handleDatabaseRestore} className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-200 hover:bg-amber-500/20">{tr('ব্যাকআপ Restore করুন', 'Restore backup')}</button>
              </div>
            </div>
          </div>
        )}
        </div>
      </main>
    </div>
  );
}
