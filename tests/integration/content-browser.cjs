const assert = require('node:assert/strict');

module.exports = async function content({page,phase,origin,snap,button,title,errors}) {
  const alert = page.locator('main').getByRole('alert');
  const link = href => page.locator('a[href="'+href+'"]');
  const chart = async () => {
    await title('Lá số minh họa');
    await page.locator('[data-palace]').last().waitFor();
    assert.equal(await page.locator('[data-palace]').count(),12);
    assert.equal(await page.locator('[data-palace] li').first().innerText(),'Sao thử');
  };
  switch(phase) {
    case 'content-draft': {
      page.on('request', r => {
        const path = new URL(r.url()).pathname;
        if (r.method() !== 'GET' || (path.startsWith('/v1/') &&
            path !== '/v1/examples/default' && !path.startsWith('/v1/pages/'))) errors.push('unexpected request');
      });
      await page.goto(origin);
      await page.getByRole('link',{name:'Xem lá số mẫu'}).waitFor();
      await snap('home');
      const topics = await page.locator('a[href^="/thong-tin/"]').evaluateAll(list=>list.map(a=>a.pathname));
      assert.equal(new Set(topics).size,10);
      for (const path of topics) {
        await link(path).click();
        await title('QA '+path.split('/').pop());
        await page.getByText('Phiên bản 1').waitFor();
        await link('/').click();
      }
      await link('/mau').focus();
      await page.keyboard.press('Enter');
      await alert.filter({hasText:'chưa được công bố'}).waitFor();
      await snap('draft');
      await link('/thong-tin/huong-dan').click();
      await page.getByText('Tài liệu thử huong-dan').waitFor();
      await snap('guide');
      await page.goto(origin+'/mau');
      await alert.waitFor();
      break;
    }
    case 'content-chart':
      await page.setViewportSize({width:360,height:844});
      await button('Thử lại').press('Enter');
      await chart();
      assert.equal(await button('Danh sách').getAttribute('aria-pressed'),'true');
      await snap('list');
      await button('Lưới').press('Space');
      assert.equal(await button('Lưới').getAttribute('aria-pressed'),'true');
      await chart();
      await snap('grid');
      await page.keyboard.press('Tab');
      assert(await button('Danh sách').evaluate(e=>e===document.activeElement));
      await page.keyboard.press('Enter');
      await chart();
      assert.equal(await page.locator('form').count(),0);
      assert.deepEqual(await page.context().cookies(),[]);
      assert.equal(await page.evaluate(()=>localStorage.length+sessionStorage.length),0);
      break;
    case 'content-updated':
      await link('/thong-tin/huong-dan').click();
      await title('QA v2');
      await page.getByText('Phiên bản 2').waitFor();
      break;
    case 'content-rollback':
      await page.reload();
      await title('QA huong-dan');
      await page.getByText('Phiên bản 1').waitFor();
      assert.equal((await page.goto(origin+'/thong-tin/unknown')).status(),404);
      await title('Không tìm thấy trang');
      await page.getByRole('link',{name:'Về trang chủ'}).click();
      await link('/mau').waitFor();
      break;
    case 'content-down': {
      const [response] = await Promise.all([
        page.waitForResponse(r => r.url() === origin+'/v1/examples/default'),
        link('/mau').click()
      ]);
      assert.equal(response.status(),503);
      assert.equal((await response.json()).code,'CONTENT_UNAVAILABLE');
      await alert.filter({hasText:'Chưa tải được'}).waitFor();
      await snap('unavailable');
      break;
    }
    case 'content-retry':
      await button('Thử lại').click();
      await chart();
      break;
    case 'content-withdrawn':
      await page.reload();
      await alert.waitFor();
      assert.equal(await page.locator('[data-palace]').count(),0);
      break;
    default: throw new Error('Unknown phase');
  }
};
