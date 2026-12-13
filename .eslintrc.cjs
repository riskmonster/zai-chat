module.exports = {
  root: true,
  extends: [
    'eslint:recommended',
    'taro/react',
    'plugin:@typescript-eslint/strict-type-checked',
    'plugin:@typescript-eslint/stylistic-type-checked',
    'plugin:jsx-a11y/recommended',
    'plugin:react-you-might-not-need-an-effect/legacy-strict',
    'prettier',
  ],
  parser: '@typescript-eslint/parser',
  parserOptions: {
    projectService: {
      allowDefaultProject: ['src/pages/chat/models/__architecture_probe__.ts'],
    },
    tsconfigRootDir: __dirname,
  },
  plugins: ['@typescript-eslint', 'check-file'],
  settings: {
    'import/resolver': {
      typescript: {
        alwaysTryTypes: true,
        project: './tsconfig.json',
      },
    },
  },
  rules: {
    'array-callback-return': 'error',
    curly: ['error', 'all'],
    'default-case-last': 'error',
    eqeqeq: ['error', 'always'],
    'import/first': 'error',
    'import/newline-after-import': 'error',
    'import/no-duplicates': 'error',
    'import/no-mutable-exports': 'error',
    'import/no-self-import': 'error',
    'import/no-useless-path-segments': 'error',
    'no-alert': 'error',
    'no-console': 'error',
    'no-else-return': ['error', { allowElseIf: false }],
    'no-implicit-coercion': 'error',
    'no-lone-blocks': 'error',
    'no-nested-ternary': 'error',
    'no-param-reassign': ['error', { props: true }],
    'no-promise-executor-return': 'error',
    'no-return-assign': 'error',
    'no-throw-literal': 'error',
    'no-unneeded-ternary': 'error',
    'no-useless-call': 'error',
    'no-useless-concat': 'error',
    'no-useless-return': 'error',
    'no-warning-comments': [
      'error',
      {
        location: 'anywhere',
        terms: ['todo', 'fixme', 'xxx'],
      },
    ],
    'object-shorthand': ['error', 'always'],
    'prefer-const': 'error',
    'prefer-object-spread': 'error',
    'prefer-template': 'error',
    radix: 'error',
    'react/jsx-uses-react': 'off',
    'react/react-in-jsx-scope': 'off',
    'react/jsx-boolean-value': ['error', 'never'],
    'react/jsx-no-useless-fragment': 'error',
    'react/self-closing-comp': 'error',
    'react/function-component-definition': [
      'error',
      {
        namedComponents: 'function-declaration',
        unnamedComponents: 'function-expression',
      },
    ],
    'react-hooks/exhaustive-deps': 'error',
    'react-hooks/rules-of-hooks': 'error',
    '@typescript-eslint/await-thenable': 'error',
    '@typescript-eslint/consistent-type-imports': [
      'error',
      {
        prefer: 'type-imports',
        fixStyle: 'separate-type-imports',
      },
    ],
    '@typescript-eslint/consistent-type-definitions': ['error', 'interface'],
    '@typescript-eslint/consistent-type-exports': 'error',
    '@typescript-eslint/explicit-module-boundary-types': 'error',
    '@typescript-eslint/no-floating-promises': 'error',
    '@typescript-eslint/no-misused-promises': 'error',
    '@typescript-eslint/no-unnecessary-type-assertion': 'error',
    '@typescript-eslint/no-import-type-side-effects': 'error',
    '@typescript-eslint/naming-convention': [
      'error',
      ...require('./.eslint-naming-convention.cjs'),
    ],
    '@typescript-eslint/no-unused-vars': [
      'error',
      {
        argsIgnorePattern: '^_',
        caughtErrors: 'all',
        ignoreRestSiblings: true,
        varsIgnorePattern: '^_',
      },
    ],
    '@typescript-eslint/prefer-readonly': 'error',
    '@typescript-eslint/strict-boolean-expressions': 'error',
    '@typescript-eslint/switch-exhaustiveness-check': [
      'error',
      {
        allowDefaultCaseForExhaustiveSwitch: false,
        considerDefaultExhaustiveForUnions: true,
        requireDefaultForNonUnion: true,
      },
    ],
    'check-file/filename-blocklist': [
      'error',
      {
        '**/hooks/!(use*).{ts,tsx}': 'use*.{ts,tsx}',
      },
    ],
    'import/no-cycle': [
      'error',
      {
        maxDepth: 10,
      },
    ],
    'import/no-restricted-paths': [
      'error',
      {
        zones: [
          {
            target: './src/shared',
            from: './src/pages',
          },
        ],
      },
    ],
  },
  overrides: [
    {
      files: ['config/**/*.ts', 'scripts/**/*.mjs'],
      env: {
        node: true,
      },
    },
    {
      files: ['src/pages/**/*.{ts,tsx}'],
      rules: {
        'check-file/folder-match-with-fex': [
          'error',
          {
            'use*.{ts,tsx}': '**/{hooks,ui/*}/',
          },
        ],
      },
    },
    {
      files: ['src/pages/**/models/**/*.{ts,tsx}'],
      rules: {
        '@typescript-eslint/no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: [
                  '@/generated/**',
                  '@/shared/api/**',
                  '@/shared/config/**',
                  '@/pages/**',
                  'react',
                  'react/*',
                  'zustand',
                  'zustand/*',
                  '@tarojs/*',
                  '@taroify/*',
                ],
                message: 'Page models must stay framework-free and transport-free.',
              },
            ],
          },
        ],
      },
    },
    {
      files: ['src/pages/**/store/**/*.{ts,tsx}'],
      rules: {
        '@typescript-eslint/no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: [
                  '@/generated/**',
                  '@/shared/api/**',
                  '@/shared/config/**',
                  '@/pages/**',
                  'react',
                  'react/*',
                  '@tarojs/*',
                ],
                message: 'Page stores must contain synchronous state only.',
              },
            ],
          },
        ],
      },
    },
    {
      files: ['src/pages/**/hooks/**/*.{ts,tsx}'],
      rules: {
        '@typescript-eslint/no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: ['@/generated/**', '@/shared/api/**'],
                message: 'Page hooks must go through page services, not transports.',
              },
            ],
          },
        ],
      },
    },
    {
      files: ['src/pages/**/views/**/*.{ts,tsx}'],
      rules: {
        '@typescript-eslint/no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: [
                  '@/generated/**',
                  '@/shared/api/**',
                  '@/shared/config/**',
                  'zustand',
                  'zustand/*',
                  '@tarojs/*',
                  '@taroify/*',
                ],
                message: 'Page views must render view models and shared UI only.',
              },
            ],
          },
        ],
      },
    },
    {
      files: ['src/shared/**/*.{ts,tsx}'],
      rules: {
        '@typescript-eslint/no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: ['@/pages/**'],
                message: 'Shared code cannot depend on application code.',
              },
            ],
          },
        ],
      },
    },
    {
      files: ['src/pages/**/index.tsx', 'src/pages/**/detail.tsx'],
      rules: {
        '@typescript-eslint/no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: ['@/generated/**', '@/shared/api/**', '@/shared/config/**'],
                message: 'Page entries must compose hooks, views and models only.',
              },
            ],
          },
        ],
      },
    },
    {
      files: ['src/pages/**/services/**/*.{ts,tsx}'],
      rules: {
        '@typescript-eslint/no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: [
                  '@/generated/**',
                  '@/service/**',
                  '@/services/**',
                  '@/pages/**',
                  'react',
                  'react/*',
                ],
                message: 'Page services may call shared API transports and page models only.',
              },
            ],
          },
        ],
      },
    },
  ],
  ignorePatterns: ['dist/**', 'coverage/**', 'node_modules/**', 'src/generated/**', '.cache/**'],
}
