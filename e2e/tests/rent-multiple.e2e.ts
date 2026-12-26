import { test, expect } from 'e2e';

test.describe('charge above the rent', () => {
  test('quotes the charge for staying and links to the law', async ({ app, screen }) => {
    await app.open('/');
    await screen.getByLabel(/^Umowa w pliku PDF/).setInputFiles('../contracts/synthetic/okazjonalny-300-procent-czynszu.pdf');
    await screen.getByRole('radio', /^Najem okazjonalny/).check();
    await screen.getByRole('radio', /^Nie prowadzi działalności/).check();
    await screen.getByRole('button', 'Dalej: podgląd tekstu').tap();
    await screen.getByRole('button', 'Wyślij i sprawdź').tap();

    const finding = screen.getByRole('article').filter({ hasText: 'Opłata za pozostanie w lokalu' });
    await expect(finding).toContainText('Warto sprawdzić');
    await expect(finding).toContainText('odszkodowanie w wysokości 300% miesięcznego czynszu');
    await expect(finding.getByRole('link', 'art. 18 ust. 1 i 2')).toBeVisible();
  });
});
