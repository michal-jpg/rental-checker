import { test, expect } from 'e2e';

test.describe('deposit check', () => {
  const contract = '../contracts/synthetic/okazjonalny-kaucja-8x.pdf';

  test.beforeEach(async ({ app }) => {
    await app.open('/');
  });

  test('shows each finding with its quote and legal source', async ({ screen }) => {
    await screen.getByLabel(/^Umowa w pliku PDF/).setInputFiles(contract);
    await screen.getByRole('radio', /^Najem okazjonalny/).check();
    await screen.getByRole('radio', /^Nie prowadzi działalności/).check();
    await screen.getByRole('button', 'Dalej: podgląd tekstu').tap();
    await screen.getByRole('button', 'Wyślij i sprawdź').tap();

    const finding = screen.getByRole('article').filter({ hasText: 'Wysokość kaucji' });
    await expect(finding).toContainText('Prawdopodobna sprzeczność z prawem');
    await expect(finding).toContainText('kaucję zabezpieczającą w wysokości 20 000,00 zł');
    await expect(finding.getByRole('link', 'art. 19a ust. 4')).toBeVisible();

    const returned = screen.getByRole('article').filter({ hasText: 'Zwrot kaucji' });
    await expect(returned).toContainText('Bez uwag w tym punkcie');
    await expect(returned).toContainText('w ciągu miesiąca od dnia opróżnienia lokalu');
    await expect(returned.getByRole('link', 'art. 19a ust. 5')).toBeVisible();
  });
});
