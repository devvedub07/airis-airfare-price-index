// recharts measures its container; jsdom has no layout engine.
globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
