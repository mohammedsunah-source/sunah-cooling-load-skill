# SUNAH MCP — تنفيذ OAuth 2.1 مع Auth0

## ما تم تنفيذه في هذا الفرع
- استبدال مفتاح Bearer المشترك بمكوّن Auth0JWTVerifier.
- التحقق من JWT بتوقيع RS256 باستخدام JWKS من Auth0 مع تخزين مفاتيح مؤقت.
- فرض iss وaud وexp وsub مع هامش زمني 30 ثانية.
- قراءة الصلاحيات من scope أو permissions.
- توصيل TokenVerifier وAuthSettings الرسميين من MCP Python SDK.
- تفعيل Protected Resource Metadata (RFC 9728) التي يولدها SDK.
- فرض الصلاحية الأساسية sunah:access على اتصال MCP.
- إزالة الاعتماد التشغيلي على SUNAH_API_TOKEN.
- لم تتغير محركات الحساب أو أدوات DXF.

## القيم الثابتة المعتمدة من Render
عنوان الخدمة: https://sunah-cooling-load-mcp.onrender.com
عنوان مورد MCP/Audience: https://sunah-cooling-load-mcp.onrender.com/mcp
يجب أن يكون Auth0 API Identifier مطابقاً حرفياً لعنوان المورد أعلاه.

## إعداد Auth0 المطلوب يدوياً
التطبيق الذي ظهر في صور المستخدم هو Regular Web Application. هذا ليس بحد ذاته API لمورد MCP.
1. Auth0 Dashboard > Applications > APIs > Create API.
2. Name: SUNAH MCP API.
3. Identifier: https://sunah-cooling-load-mcp.onrender.com/mcp (مطابقة حرفية).
4. Signing Algorithm: RS256.
5. فعّل RBAC، وفعّل Add Permissions in the Access Token.
6. أضف Permission واحدة: sunah:access.
7. فعّل Resource Parameter Compatibility Profile إذا ظهر الخيار في إعدادات API، لمواءمة معامل resource الذي يستخدمه عميل MCP.
8. احتفظ بنطاق Tenant Domain الكامل كما يظهر في Auth0. لا تستخدم قيمة مقتطعة من الصورة.
9. لا تضع Client Secret في Render أو GitHub. Auth0 يصدر التوكنات، وSUNAH يتحقق منها فقط.

## Render
أضيف إلى render.yaml متغير AUTH0_DOMAIN غير متزامن، وSUNAH_MCP_RESOURCE_URL بالقيمة العامة أعلاه.
أدخل AUTH0_DOMAIN الحقيقي في Render بعد تأكيده من لوحة Auth0. لا تضف AUTH0_CLIENT_SECRET أو SUNAH_API_TOKEN.

## ما لا يزال يتطلب إجراء من مالك الحساب
- إدخال Auth0 Tenant Domain الحقيقي في Render؛ لا يمكن استخلاصه كاملاً من الصور المقتطعة.
- إنشاء API والـPermission أعلاه داخل Auth0.
- ربط عميل MCP وإكمال OAuth Authorization Code + PKCE. خادم MCP هنا Resource Server ولا يصدر رموز الدخول بنفسه.
- تأكيد أن العميل يدعم OAuth discovery وProtected Resource Metadata.

## اختبار القبول بعد النشر
- GET https://sunah-cooling-load-mcp.onrender.com/.well-known/oauth-protected-resource/mcp يجب أن يعرض resource وauthorization_servers وscopes_supported.
- طلب MCP دون توكن يجب أن يرجع 401 مع WWW-Authenticate وresource_metadata.
- JWT بتوقيع أو issuer أو audience أو انتهاء غير صحيح يجب أن يُرفض 401.
- JWT صالح دون sunah:access يجب أن يُرفض 403.
- JWT صالح مع sunah:access يجب أن يسمح بطلب MCP.
- اختبار sunah_run_selftest هو اختبار اتساق داخلي فقط وليس شهادة ASHRAE 140.

## ملاحظة توافق
الكود يستخدم واجهة TokenVerifier/AuthSettings المتاحة في MCP Python SDK 1.30+ ويعيد حقول AccessToken الأساسية فقط.