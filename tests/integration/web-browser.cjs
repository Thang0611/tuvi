// Opt-in Chromium test, controlled over stdin by test_web_docker.py.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {createInterface} = require('node:readline');
const {chromium} = require('playwright');
const [origin, secrets, evidence, sha] = process.argv.slice(2);
const secret = user => fs.readFileSync(secrets + '/status_' + user, 'utf8').trim();
const viewports = [360,390,768,1440];

// Every check is over when this runs, so a close that hangs is reported and does not fail the suite.
async function shut(name, closing) {
  let timer;
  const late = new Promise(resolve => { timer = setTimeout(resolve, 5000, true) });
  if (await Promise.race([closing, late]) === true) console.error(name + ' did not close within 5 s');
  clearTimeout(timer);
}

async function main() {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM || '/usr/bin/chromium'});
  try {
    const clientCertificates = origin.startsWith('https://') ? [{
      origin, certPath: secrets+'/tls/client.crt', keyPath: secrets+'/tls/client.key'
    }] : undefined;
    const context = await browser.newContext({reducedMotion:'reduce', locale:'vi-VN', clientCertificates});
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    const errors = [], codes = [], recent = [];
    // For a failure report only: the last replies, without identifiers or bodies.
    const seen = (r, result) => recent.push(`${new Date().toISOString().slice(14,23)} ${r.method()} ` +
      `${new URL(r.url()).pathname.replace(/[0-9a-f-]{36}/g,'{id}')} ${result}`) > 25 && recent.shift();
    page.on('response', r => seen(r.request(), r.status()));
    page.on('requestfailed', r => seen(r, r.failure()?.errorText));
    page.on('pageerror', () => errors.push('page error'));
    page.on('request', r => {
      if(new URL(r.url()).origin !== origin || r.url().includes(secret('admin'))) errors.push('unexpected URL');
    });
    page.on('response', r => {
      if (r.url().endsWith('/v1/internal/status')) {
        codes.push(r.status());
        if(!r.headers()['cache-control']?.includes('no-store') || !r.headers()['x-request-id']) errors.push('response headers');
      }
    });
    const title = name => page.getByRole('heading',{name,exact:true}).waitFor();
    const button = name => page.getByRole('button',{name,exact:true});
    const user = page.getByLabel('Tài khoản',{exact:true});
    const password = page.getByLabel('Mật khẩu',{exact:true});
    const login = async (role, value=secret(role)) => {
      await user.fill(role);
      await password.fill(value);
      await password.press('Enter');
    };
    // Staff in S07 and S08 work in a window of their own.
    async function snap(name, view = page) {
      const fit = async () =>
        assert(await view.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      for (const width of viewports) {
        await view.setViewportSize({width,height:width === 1440 ? 960 : 844});
        await fit();
        await view.screenshot({path:evidence+'/'+name+'-'+width+'.png',fullPage:true});
      }
      await view.setViewportSize({width:360,height:844});
      await view.evaluate(() => document.documentElement.style.fontSize = '200%');
      await fit();
      if(name==='login') {
        const brand = await page.locator('.brand').boundingBox();
        assert(brand && brand.y + brand.height <= (await page.locator('form').boundingBox()).y);
      }
      await view.evaluate(() => document.documentElement.style.fontSize = '');
      await view.setViewportSize({width:1440,height:960});
    }
    const status = (key,value) =>
      page.locator(`[data-service="${key}"][data-status="${value}"]`).waitFor();
    async function refresh() {
      const response = page.waitForResponse(r=>r.url().endsWith('/v1/internal/status'));
      await button('Làm mới').click();
      await response;
    }
    try { for await (const phase of createInterface({input:process.stdin})) {
      if(phase.startsWith('chart-')) {
        await require('./chart-browser.cjs')({page,phase,origin,snap,button,title,errors});
      } else if(phase.startsWith('preview-')) {
        await require('./preview-browser.cjs')({page,phase,origin,snap,button,title,errors});
      } else if(phase.startsWith('content-')) {
        await require('./content-browser.cjs')({page,phase,origin,snap,button,title,errors});
      } else if(phase.startsWith('account-')) {
        await require('./account-browser.cjs')({page,phase,origin,snap,button,title,errors});
      } else if(phase.startsWith('admin-')) {
        await require('./admin-browser.cjs')({page,phase,origin,snap,button,title,errors,secrets});
      } else if(phase.startsWith('reading-')) {
        await require('./reading-browser.cjs')({page,phase,origin,snap,button,title,errors,secrets,browser,
          options:{reducedMotion:'reduce',locale:'vi-VN',clientCertificates}});
      } else if(phase.startsWith('ticket-')) {
        await require('./tickets-browser.cjs')({page,phase,origin,snap,button,title,errors,secrets,browser,
          options:{reducedMotion:'reduce',locale:'vi-VN',clientCertificates}});
      } else if(phase.startsWith('chat-')) {
        await require('./chat-browser.cjs')({page,phase,origin,snap,button,errors,secrets,browser,
          options:{reducedMotion:'reduce',locale:'vi-VN',clientCertificates}});
      } else if(phase.startsWith('shop-')) {
        await require('./shop-browser.cjs')({page,phase,origin,snap,button,errors,secrets,browser,
          options:{reducedMotion:'reduce',locale:'vi-VN',clientCertificates}});
      } else if(phase.startsWith('report-')) {
        await require('./reports-browser.cjs')({page,phase,origin,snap,button,errors,secrets});
      } else if(phase==='baseline') {
        await page.clock.install();
        await page.goto(origin+'/internal/status');
        await title('Đăng nhập nội bộ');
        assert.equal(new URL(page.url()).pathname,'/internal/status');
        assert(!(await page.content()).includes(sha));
        assert.equal(codes.length,0);
        await snap('login');
        await user.fill('Quản trị viên thử nghiệm '.repeat(4));
        await password.fill('test');
        await button('Hiện mật khẩu').click();
        assert.equal(await password.getAttribute('type'),'text');
        await button('Ẩn mật khẩu').click();
        assert.equal(await password.getAttribute('type'),'password');
        await user.clear();
        await password.clear();
        await user.focus();
        await page.keyboard.press('Tab');
        assert(await password.evaluate(e=>e===document.activeElement && getComputedStyle(e).outlineStyle !== 'none'));
        await page.keyboard.press('Enter');
        await page.getByRole('alert').filter({hasText:'Vui lòng nhập tài khoản.'}).waitFor();
        assert(await user.evaluate(e=>e===document.activeElement));
        assert.equal(await user.getAttribute('aria-invalid'),'true');
        await page.route('**/v1/internal/status',r=>r.abort(),{times:1});
        await login('admin');
        await page.getByRole('alert').filter({hasText:'Không thể kết nối'}).waitFor();
        await title('Đăng nhập nội bộ');
        assert.equal(await button('Đăng xuất').count(),0);
        await login('admin','a'.repeat(187));
        await page.getByText(/186 byte/).waitFor();
        assert(await password.evaluate(e=>e.getAttribute('aria-invalid')==='true' && e===document.activeElement));
        await login('admin','incorrect');
        await page.getByText(/chưa đúng/i).waitFor();
        assert.equal(codes.at(-1),401);
        await login('viewer');
        await page.getByText(/không có quyền/i).waitFor();
        assert.equal(codes.at(-1),403);
        await login('admin');
        await title('Trạng thái hệ thống');
        await status('worker','healthy');
        assert.equal(codes.at(-1),200);
        assert((await page.locator('body').innerText()).includes(sha.slice(0,8)));
        assert(!(await page.content()).includes(secret('admin')));
        assert(await page.evaluate(()=>!localStorage.length && !sessionStorage.length && !document.cookie));
        await snap('status');
        const updated = page.waitForResponse(r=>r.url().endsWith('/v1/internal/status'));
        await page.clock.fastForward(31000);
        await updated;
        await status('worker','healthy');
        await button('Chi tiết bản dựng').click();
        await page.getByRole('dialog').waitFor();
        assert((await page.getByRole('dialog').innerText()).includes(sha));
        await page.keyboard.press('Escape');
        assert(await button('Chi tiết bản dựng').evaluate(e=>e===document.activeElement));
        let resume;
        const pause = new Promise(resolve=>{resume=resolve});
        await page.route('**/v1/internal/status',async route=>{await pause;await route.continue()},{times:1});
        const before=codes.length;
        const pending=refresh();
        await page.getByText('Đang kiểm tra…',{exact:true}).first().waitFor();
        await snap('loading');
        resume();
        await pending;
        assert.equal(codes.length,before+1);
      } else if(phase==='redis') {
        await refresh();
        await status('redis','unavailable');
        await status('worker','unknown');
        await page.getByText('Chưa xác định được lần xử lý thành công gần nhất').waitFor();
        await snap('redis');
      } else if(phase==='db') {
        await refresh();
        await status('database','unavailable');
        await snap('database');
      } else if(phase==='api') {
        await refresh();
        await button('Thử lại').waitFor();
        assert.equal(await page.locator('[data-service]').count(),0);
        await snap('error');
      } else if(phase==='recover') {
        await button('Thử lại').click();
        await status('database','healthy');
        await status('worker','healthy');
        // API degrades, revokes access or returns after logout. No stale state may reappear.
        await page.route('**/v1/internal/status',route=>route.continue({
          headers:{...route.request().headers(),authorization:'Basic '+Buffer.from('viewer:'+secret('viewer')).toString('base64')}
        }),{times:1});
        await refresh();
        await page.getByText(/không có quyền/i).waitFor();
        assert.equal(await page.locator('[data-service]').count(),0);
        await login('admin');
        await status('worker','healthy');
        await page.goto(origin+'/missing');
        await page.goBack();
        await title('Đăng nhập nội bộ');
        await login('admin');
        await status('worker','healthy');
        await page.reload();
        await title('Đăng nhập nội bộ');
        assert.equal(await page.locator('[data-service]').count(),0);
        await login('admin');
        await status('worker','healthy');
        let release, finish;
        const settled = new Promise(resolve=>{finish=resolve});
        const wait = new Promise(resolve=>{release=resolve});
        await page.route('**/v1/internal/status',async route=>{
          const response = await route.fetch();
          await wait;
          await route.fulfill({response}).catch(()=>{});
          finish();
        },{times:1});
        await button('Làm mới').click();
        await button('Đang kiểm tra…').waitFor();
        await button('Đăng xuất').click();
        release();
        await settled;
        await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
        assert.equal(await page.locator('[data-service]').count(),0);
        await title('Đăng nhập nội bộ');
        assert(!(await page.content()).includes(sha));
        assert.equal(await password.inputValue(),'');
        const res = await page.goto(origin+'/missing');
        assert.equal(res.status(),404);
        await snap('404');
      } else throw new Error('Unknown phase');
      assert.deepEqual(errors,[]);
      console.log(JSON.stringify({phase,codes}));
    } } catch (error) {
      console.error(recent.join('\n'));
      await page.screenshot({path:evidence+'/failure.png',fullPage:true}).catch(()=>{});
      throw error;
    }
    await shut('context', context.close());
  } finally { await shut('browser', browser.close()) }
}
// Without this exit the process now and then stayed alive after its last check, in about one run of twelve.
// Playwright stops its Chromium with the process.
main().then(()=>process.exit(0), e=>{console.error((String(e.stack).match(/integration\/[\w-]+\.cjs:\d+/g)||[]).join(' < '));console.error(String(e).replaceAll(secret('admin'),'***').replaceAll(secret('viewer'),'***').slice(0,600));process.exit(1)});
