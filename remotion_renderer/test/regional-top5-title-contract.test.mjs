import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const sourcePath = join(process.cwd(), 'src', 'RegionalTop5Video.tsx');
const source = readFileSync(sourcePath, 'utf8');

const functionMatch = source.match(/export const getRegionalTop5Title = \(\s*rankMetric: RegionalTop5Props\["rank_metric"\],\s*windowDays: number,?\s*\): string => \{([\s\S]*?)\n\};/);
assert.ok(functionMatch, 'RegionalTop5Video.tsx must export getRegionalTop5Title(rankMetric, windowDays)');

const getRegionalTop5Title = new Function(
  'rankMetric',
  'windowDays',
  `${functionMatch[1]}\n//# sourceURL=getRegionalTop5Title.contract.js`,
);

assert.equal(getRegionalTop5Title('transaction_amount', 90), '이번 주 최고가 거래');
assert.equal(getRegionalTop5Title('trade_count', 28), '최근 4주 거래량');
assert.equal(getRegionalTop5Title('trade_count', 90), '최근 90일 거래량');
assert.equal(getRegionalTop5Title('trade_count', 1), '최근 1일 거래량');

const titleUsagePattern = /<div className="top5-title">\{getRegionalTop5Title\(props\.rank_metric, props\.window_days\)\} <strong>TOP5<\/strong><\/div>/;
assert.match(source, titleUsagePattern, 'visual title must call getRegionalTop5Title(props.rank_metric, props.window_days)');
