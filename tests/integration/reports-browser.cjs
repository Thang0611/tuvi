// S10: the owner of a chart asks for the PDF, leaves, comes back from the mail and takes the file.
const assert = require('node:assert/strict');
const fs = require('node:fs');

const PASSWORD = 'Mat-khau-QA-2026', CHART = 'Hồ sơ báo cáo';
let watched = false;

module.exports = async function reports({page,phase,origin,snap,button,errors,secrets}) {
  const report = state => page.locator(`[data-report=${state}]`);
  const signIn = async () => {
    const form = page.locator('[data-account-form="login"]');
    await form.locator('input[name=email]').fill('guest@example.test');
    await form.locator('input[name=password]').fill(PASSWORD);
    await form.locator('input[name=password]').press('Enter');
  };
  const take = async () => {
    const coming = page.waitForEvent('download',{timeout:20000});
    await page.locator('[data-report-download]').press('Enter');
    const file = await coming;
    assert.match(file.suggestedFilename(),/^bao-cao-TVP[2-9A-HJ-NP-Z]{8}\.pdf$/);
    return file;
  };
  if (!watched) {
    watched = true;
    page.on('request', request => {
      const url = decodeURIComponent(request.url());
      if (/2023-|example\.test|Mat-khau|Hồ sơ|TVP/.test(url)) errors.push('private URL');
    });
  }

  if (phase === 'report-ask') {
    await page.goto(origin+'/ho-so');
    await signIn();
    await button('Mở hồ sơ '+CHART).press('Enter');
    const block = page.locator('[data-reports=open]');
    await block.waitFor();
    const form = block.locator('[data-report-ask]');
    await form.waitFor();
    // It says before the button what pressing it costs: written parts do not go back.
    assert.match(await block.innerText(),/không trả lại để lấy xu được nữa/);
    await snap('report-block');
    await form.locator('button[type=submit]').press('Enter');
    await report('waiting').waitFor({timeout:15000});
    assert.match(new URL(page.url()).pathname,/^\/bao-cao\/[0-9a-f-]{36}$/);
    assert.match(await page.locator('[data-report-code]').innerText(),/^TVP[2-9A-HJ-NP-Z]{8}$/);
    assert.equal(await page.locator('[data-report-download]').count(),0);
    assert.match(await page.locator('main').innerText(),/đóng trang này/);
    await snap('report-waiting');
    await page.goto('about:blank');
  } else if (phase === 'report-ready') {
    // The mail is opened on another day, so the session is over.
    const id = fs.readFileSync(secrets+'/report','ascii');
    await page.context().clearCookies();
    await page.goto(origin+'/bao-cao/'+id);
    await signIn();
    await report('ready').waitFor();
    assert.equal(new URL(page.url()).pathname,'/bao-cao/'+id);
    await snap('report-ready');
    await (await take()).saveAs(secrets+'/bao-cao.pdf');
    const mail = page.locator('[data-report-mail=sent]');
    await mail.getByRole('button',{name:'Gửi lại thư',exact:true}).press('Enter');
    await page.locator('[data-report-mail=sending], [data-report-mail=sent]').waitFor();
    await page.getByText('Còn gửi được 2 lần').waitFor({timeout:30000});
  } else if (phase === 'report-open') {
    await page.reload();
    await report('ready').waitFor();
  } else if (phase === 'report-lost') {
    await page.locator('[data-report-download]').press('Enter');
    await page.getByRole('alert').filter({hasText:/\S/}).first().waitFor({timeout:20000});
    await report('ready').waitFor();
    await snap('report-lost');
  } else if (phase === 'report-back') {
    await take();
    // From the chart the list of reports leads back here.
    await page.getByRole('link',{name:'Mở lá số này',exact:true}).press('Enter');
    await page.locator('[data-report-item=ready]').getByRole('link').press('Enter');
    await report('ready').waitFor();
    // The same words on the page, for whoever does not want a file.
    await page.getByRole('link',{name:'Đọc trên web',exact:true}).press('Enter');
    await page.locator('[data-reading=ready] #reading-heading:focus').waitFor();
    await page.locator('[data-report-item=ready]').getByRole('link').press('Enter');
    await report('ready').waitFor();
  } else throw new Error('Unexpected phase');
  if (page.url() !== 'about:blank')
    assert(await page.evaluate(() => !localStorage.length && !sessionStorage.length && !document.cookie));
};
