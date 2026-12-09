# SUNAH MCP — إعداد Auth0 OAuth

## المتطلبات
- عنوان خدمة Render العام النهائي، مثال شكلي فقط: `https://YOUR-SERVICE.onrender.com`.
- Auth0 tenant domain.
- عميل MCP يدعم OAuth discovery وAuthorization Code + PKCE.
- لا حاجة إلى وضع Client Secret في خادم SUNAH عند استخدام Auth0 كـ Authorization Server خارجي وإصدار access tokens للـ API.

## إعداد Auth0
1. افتح Auth0 Dashboard > Applications > APIs.
2. أنشئ API باسم `SUNAH MCP API`.
3. اجعل Identifier مساوياً تماماً إلى عنوان MCP النهائي:
   `https://YOUR-SERVICE.onrender.com/mcp`
   هذا يربط قيمة resource التي يطلبها MCP client مع audience التي يتحقق منها SUNAH.
4. اختر RS256.
5. فعّل RBAC وAdd Permissions in the Access Token.
6. أضف Permission: `sunah:calculate`.
7. أنشئ/استخدم تطبيق العميل المناسب لنوع MCP client، واضبط Authorization Code + PKCE (S256).
8. سجّل Callback URL الذي يعرضه العميل نفسه. لا تستخدم عنواناً تخمينياً.
9. تحقق من أن Auth0 Discovery يعرض issuer وauthorization_endpoint وtoken_endpoint وjwks_uri.

## متغيرات Render
في خدمة `sunah-cooling-load-mcp` > Environment:

- `AUTH0_ISSUER`: قيمة `issuer` حرفياً من
  `https://YOUR_AUTH0_TENANT/.well-known/openid-configuration`
  مع الشرطة المائلة النهائية إن كانت موجودة.
- `AUTH0_AUDIENCE`: API Identifier الذي أنشأته، ويجب أن يساوي MCP resource URL أعلاه.
- `SUNAH_PUBLIC_URL`: عنوان Render الأساسي دون `/mcp`، مثال شكلي: `https://YOUR-SERVICE.onrender.com`.
- `SUNAH_REQUIRED_SCOPE`: `sunah:calculate`.

لا تضف Client Secret أو API token. لا تشارك أي سر عبر المحادثة.

## ما يفعله الخادم
- ينشر Protected Resource Metadata على:
  `/.well-known/oauth-protected-resource/mcp`
- يعيد 401 مع `WWW-Authenticate` ومرجع metadata عند غياب/فساد التوكن.
- يتحقق من توقيع RS256 باستخدام Auth0 JWKS، ومن issuer وaudience وexp وiat.
- يعيد 403 إذا لم يحتو التوكن على permission/scope المطلوب.
- لا يصدر Access Tokens ولا يدير تسجيل دخول المستخدم؛ Auth0 يقوم بذلك.

## اختبار بعد النشر
1. افتح metadata URL في المتصفح؛ يجب أن يعرض JSON فيه `resource` و`authorization_servers` و`scopes_supported`.
2. أرسل طلب MCP بلا توكن؛ يجب أن يرجع 401 وWWW-Authenticate يحتوي resource_metadata.
3. توكن من Auth0 بــ audience صحيح وpermission `sunah:calculate` يجب أن يمر.
4. توكن منتهي أو audience/issuer خاطئ يجب أن يرجع 401.
5. توكن صالح دون permission يجب أن يرجع 403.

## حدود مهمة
- نجاح نشر الكود لا يثبت أن MCP client يستطيع إكمال OAuth؛ يجب تجربة العميل الفعلي.
- لا تُرسل PR إلى المراجعة ولا تدمجه قبل نجاح Build/Deploy واختبارات HTTP وتدفق تسجيل الدخول.
