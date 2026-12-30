// Early in a month the calendar would be almost empty,
// so the demo then lives on the last day of the month before.
// It stays that many days back until the visitor leaves, also after midnight.
globalThis.daysBack ??= new Date().getDate() < 15 ? new Date().getDate() : 0;
{
  const Real = Date;
  const back = daysBack * 864e5;

  globalThis.Date = class extends Real {
    constructor(...when) {
      super(...(when.length ? when : [Real.now() - back]));
    }

    static now() {
      return Real.now() - back;
    }
  };
}
