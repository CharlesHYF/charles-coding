/**
 * 前端 Lint 规则，承接 charles-coding 里 Prettier 管不到的排版与约束
 * 创建日期：2026-09-21
 * 修改日期：2026-12-01
 */
export default [
	{
		files: ["**/*.{js,jsx,ts,tsx,vue}"],
		rules: {
			"padding-line-between-statements": [
				"error",
				{ blankLine: "always", prev: "*", next: "return" },
			],
			"lines-between-class-members": ["error", "always"],
			"object-curly-newline": ["error", { multiline: true, consistent: true }],
			// 常量按需提取，数字是否需要具名由 review 判断，lint 不拦截
			"no-magic-numbers": "off",
			"no-nested-ternary": "error",
			"no-var": "error",
			eqeqeq: ["error", "always"],
			"no-restricted-imports": [
				"error",
				{
					patterns: [],
				},
			],
		},
	},
];
