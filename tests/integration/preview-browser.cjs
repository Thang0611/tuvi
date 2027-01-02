const assert = require('node:assert/strict');

module.exports = async function preview({page,phase,origin,snap,button,title,errors}) {
  const field = id => page.locator('#'+id);
  const submit = button('Kiểm tra ngày giờ sinh');
  const alert = page.locator('#birth [role=alert]');
  const endpoint = origin+'/v1/charts/preview';
  const edit = async () => {
    await button('Sửa thông tin').click();
    await page.locator('#birth button[type=submit]:enabled').waitFor();
  };
  if(phase==='preview-form') {
    let requests = 0;
    page.on('request', request => {
      const url = request.url();
      if(url.includes('qa-private-marker') || url.includes('2023-03-22')) errors.push('private URL');
      if(url===endpoint) requests++;
      if(request.method()!=='GET' && ![endpoint,endpoint+'/delete'].includes(url)) errors.push('unexpected write');
    });
    await page.goto(origin);
    // On a telephone the whole form, its button with it, stands on the first screen.
    for (const [width,height] of [[360,800],[390,844]]) {
      await page.setViewportSize({width,height});
      await page.locator('#birth button[type=submit]:enabled').waitFor();
      const box = await submit.boundingBox();
      assert(box.y > 0 && box.y + box.height <= height,`${width}: ${JSON.stringify(box)}`);
      assert(box.height >= 44);
    }
    await page.setViewportSize({width:1440,height:960});
    await field('calendar').focus();
    await page.keyboard.press('Tab');
    assert(await field('day').evaluate(e=>e===document.activeElement && getComputedStyle(e).outlineStyle!=='none'));
    await snap('birth');
    await page.locator('.birth-more summary').press('Enter');
    for(const [id,value] of Object.entries({day:'31',month:'04',year:'2023',target_year:'2027',nickname:'qa-private-marker'}))
      await field(id).fill(value);
    await field('sex').selectOption('female');
    await field('work').selectOption('other');
    await field('relationship').selectOption('single');
    await page.setViewportSize({width:360,height:844});
    const popup = page.waitForEvent('popup');
    await page.locator('a[href="/mau"]').press('Enter');
    const sample = await popup;
    await sample.locator('main [role=alert]').filter({hasText:'chưa được công bố'}).waitFor({timeout:8000});
    await sample.close();
    assert.equal(await field('nickname').inputValue(),'qa-private-marker');
    await submit.press('Enter');
    await alert.filter({hasText:'không tồn tại'}).waitFor();
    await snap('invalid');
    await field('day').fill('22');
    await field('month').fill('03');
    for(const time of ['', '24:00', '7:30']) {
      await field('local').fill(time);
      await submit.click();
      await alert.filter({hasText:'HH:mm'}).waitFor();
    }
    assert.equal(requests,0);
    await field('local').fill('22:59');
    await submit.click();
    await title('Xác nhận thông tin');
    assert.equal(await field('lunar-date').innerText(),'01/02/2023 nhuận');
    assert.match(await field('hour-branch').innerText(),/Hợi/);
    await snap('confirmed');
    const other = await page.context().newPage();
    other.setDefaultTimeout(8000);
    await other.goto(origin);
    for(const [id,value] of Object.entries({day:'05',month:'02',year:'2000'}))
      await other.locator('#'+id).fill(value);
    await other.locator('#sex').selectOption('male');
    await other.locator('[data-hour=branch]').click();
    await other.locator('#branch:focus').waitFor();
    // A late Tý hour is accepted. The entered day is shown unchanged with a notice.
    await other.locator('#branch').selectOption('ty_late');
    await other.locator('#birth button[type=submit]').click();
    await other.locator('#confirmation dd').first().waitFor();
    // Nobody has to name the year to look at: it is the one of today.
    const now = new Intl.DateTimeFormat('en',{timeZone:'Asia/Ho_Chi_Minh',year:'numeric'}).format();
    assert((await other.locator('#confirmation dd').allInnerTexts()).includes(now));
    assert.equal(await other.locator('#lunar-date').innerText(),'01/01/2000');
    assert.match(await other.locator('#hour-branch').innerText(),/Tý muộn/);
    assert.match(await other.locator('#confirmation').innerText(),/hôm sau, 2\/1\/2000/);
    const deleted = other.waitForResponse(endpoint+'/delete');
    await other.getByRole('button',{name:'Nhập cho người khác',exact:true}).click();
    assert.equal((await deleted).status(),200);
    await other.close();
    assert.equal(await field('solar-date').innerText(),'22/03/2023');
    await edit();
    assert.equal(await field('nickname').inputValue(),'qa-private-marker');
    for(const key of ['work','relationship']) await field(key).selectOption('');
    await page.getByLabel('Âm lịch',{exact:true}).check({force:true});
    await field('month').fill('2');
    await field('day').fill('1');
    await field('leap').check();
    await field('local').fill('01:00');
    await field('estimated').check();
    await submit.click();
    await title('Xác nhận thông tin');
    assert.equal(await field('solar-date').innerText(),'22/03/2023');
    assert.match(await field('hour-branch').innerText(),/Sửu/);
    await edit();
    await page.locator('[data-hour=unknown]').click();
    let release;
    const hold = new Promise(resolve=>{ release=resolve; });
    await page.route(endpoint,async route=>{ await hold; await route.continue(); },{times:1});
    const sent = page.waitForRequest(endpoint);
    await submit.click();
    await sent;
    assert(await submit.isDisabled());
    await field('birth').evaluate(form=>form.requestSubmit());
    await field('day').fill('2');
    const removed = page.waitForResponse(endpoint+'/delete');
    release();
    assert.equal((await removed).status(),200);
    assert.equal(requests,3);
    assert.equal(await field('confirmation').count(),0);
    assert.equal(await field('day').inputValue(),'2');
    await page.route(endpoint,r=>r.abort(),{times:1});
    await submit.click();
    await alert.waitFor();
    await field('day').fill('3');
  } else if(phase==='preview-down') {
    const response = page.waitForResponse(endpoint);
    await submit.click();
    assert.equal((await response).status(),503);
    await alert.waitFor();
    assert.equal(await field('day').inputValue(),'3');
  } else if(phase==='preview-retry') {
    await submit.click();
    await title('Xác nhận thông tin');
    assert.equal(await field('solar-date').innerText(),'24/03/2023');
    assert.equal(await field('hour-branch').innerText(),'Chưa biết');
    await button('Nhập cho người khác').click();
    await page.locator('#birth button[type=submit]:enabled').waitFor();
    for(const key of ['nickname','day','year','local','sex','work','relationship'])
      assert.equal(await field(key).inputValue(),'');
    await field('nickname').fill('qa-private-marker');
    await button('Xóa nháp').click();
    assert.equal(await field('nickname').inputValue(),'');
    assert.equal(page.url(),origin+'/');
    assert(await page.evaluate(()=>!localStorage.length && !sessionStorage.length && !document.cookie.includes('tuvi_guest')));
  } else throw new Error('Unexpected phase');
};
