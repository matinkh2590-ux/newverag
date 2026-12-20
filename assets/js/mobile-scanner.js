import { BrowserMultiFormatReader } from '@zxing/browser';

const root = document.querySelector('main[data-token]');
const input = document.getElementById('scan-file');
const status = document.getElementById('status');
const codeView = document.getElementById('code');
const token = root?.dataset.token;
const reader = new BrowserMultiFormatReader();
let busy = false;

if (input && status && token) {
  input.addEventListener('change', async () => {
    if (busy) return;
    const file = input.files?.[0];
    if (!file) return;
    busy = true;
    status.textContent = 'در حال شناسایی بارکد تصویر…';
    codeView.textContent = '';
    const imageUrl = URL.createObjectURL(file);
    try {
      const image = new Image();
      image.src = imageUrl;
      await image.decode();
      const result = await reader.decodeFromImageElement(image);
      const barcode = result.getText();
      if (!barcode || barcode.length > 128) throw new Error('کد بارکد معتبر نیست.');
      status.textContent = 'بارکد شناسایی شد؛ در حال ارسال به دسکتاپ…';
      codeView.textContent = barcode;
      const response = await fetch('/api/scan/' + encodeURIComponent(token), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ barcode })
      });
      if (!response.ok) throw new Error('نشست اسکن منقضی شده یا ارسال انجام نشد.');
      status.textContent = 'بارکد با موفقیت به نرم‌افزار دسکتاپ ارسال شد.';
      input.disabled = true;
    } catch (error) {
      status.textContent = error?.message || 'بارکدی در تصویر پیدا نشد؛ دوباره عکس بگیرید.';
      input.value = '';
    } finally {
      URL.revokeObjectURL(imageUrl);
      busy = false;
    }
  });
}
