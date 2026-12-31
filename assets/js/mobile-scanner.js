import { BrowserMultiFormatReader } from '@zxing/browser';

const root = document.querySelector('main[data-token]');
const video = document.getElementById('scan-video');
const status = document.getElementById('status');
const codeView = document.getElementById('code');
const token = root?.dataset.token;
const reader = new BrowserMultiFormatReader();
let lastCode = '';
let lastResultAt = 0;
let controls = null;
let active = false;

const setStatus = message => { if (status) status.textContent = message; };

if (root && video && status && token) {
  const start = async () => {
    try {
      setStatus('در حال فعال‌سازی دوربین… در صورت درخواست، اجازه دسترسی بدهید.');
      controls = await reader.decodeFromVideoDevice(undefined, video, async result => {
        if (!active) return;
        const now = Date.now();
        if (!result) {
          if (now - lastResultAt > 700) lastCode = '';
          return;
        }
        const barcode = result.getText()?.trim();
        if (!barcode || barcode.length > 128) return;
        lastResultAt = now;
        if (barcode === lastCode) return;
        lastCode = barcode;
        try {
          const response = await fetch('/api/scan/' + encodeURIComponent(token), {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ barcode })
          });
          if (!response.ok) throw new Error('ارسال بارکد انجام نشد؛ اتصال را بررسی کنید.');
          codeView.textContent = barcode;
          setStatus('بارکد ارسال شد. کالا را کنار بگذارید و بارکد بعدی را مقابل دوربین بگیرید.');
        } catch (error) {
          setStatus(error?.message || 'ارتباط با نرم‌افزار دسکتاپ قطع شد.');
        }
      });
      active = true;
      setStatus('دوربین فعال است؛ بارکدها را یکی‌یکی مقابل دوربین نگه دارید.');
    } catch (error) {
      setStatus('دوربین فعال نشد. دسترسی دوربین را در مرورگر مجاز کنید و صفحه را دوباره باز کنید. ' + (error?.message || ''));
    }
  };
  window.addEventListener('pagehide', () => {
    active = false;
    controls?.stop();
  }, { once: true });
  start();
}
