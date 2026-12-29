import js from "@eslint/js";
import ts from "typescript-eslint";
import next from "@next/eslint-plugin-next";

export default [
  { ignores: [".next/**", "coverage/**", ".test-dist/**"] },
  js.configs.recommended,
  ...ts.configs.recommended,
  {
    files: ["**/*.tsx"],
    plugins: { "@next/next": next },
    rules: { ...next.configs.recommended.rules, ...next.configs["core-web-vitals"].rules }
  }
];
