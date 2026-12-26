import react from 'eslint-plugin-react'
export default [{files:['**/*.jsx','**/*.js'],plugins:{react},languageOptions:{parserOptions:{ecmaFeatures:{jsx:true}},globals:{window:'readonly',crypto:'readonly',navigator:'readonly',localStorage:'readonly',document:'readonly',setInterval:'readonly',clearInterval:'readonly'}},rules:{'no-undef':'error','no-unused-vars':'error','react/jsx-uses-react':'error','react/jsx-uses-vars':'error','react/jsx-key':'error'}}]

