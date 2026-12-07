Nidavellir genel olarak **low-overhead syntax** ile statik *type compilation* sunmak amacıyla geliştiriliyor. Syntax sade ve Python'a benzer şekilde tasarlandı ancak Python'dan farklılıkları da var.

Nidavellir'in çözmeye çalıştığı temel sorun, low-level programlamanın göz korkutucu ve zahmetli taraflarını mümkün olduğunca ortadan kaldırmak. Tip tanımlama, integer range hesaplama gibi geliştiricinin sürekli uğraşmak zorunda kaldığı bazı işleri otomatikleştirerek bu yükü azaltmayı hedefliyor. Amaç, low-level kontrolü ve performansı korurken gereksiz ameleliği ortadan kaldırmak.

Herhangi bir tip belirtmenize gerek kalmadan otomatik olarak tip çıkarımı yapıyor ve kodu en alt seviyeye kadar indiriyor. Şimdilik backend olarak C kullanılsa da yazılan kod mümkün olan en alt seviyeye kadar indirgeniyor. C, yalnızca GCC'yi daha kolay kullanabilmek ve debugging sürecini kolaylaştırmak amacıyla tercih edildi. Yalnızca backend değiştirilerek, diğer katmanlara dokunulmadan LLVM BC üzerinde de temsil edilebilir.

Dil, C üzerinde temsil ediliyor diye projeyi bir transpiler ile karıştırmamak gerekiyor. Bu bir compiler ve dil projesi. Tasarım mimarisi şu şekilde ilerliyor:

`LEXER -> Parser -> AST -> Semantic -> Auto Type Def -> HIR -> HIR Passes -> LIR -> Backend`

Kod mimarisi açısından şu an `dev` branch'i MVP protokolüyle tasarlanmış durumda. Ancak `new-ast-policy` branch'i, tüm mimariyi yeniden yazdığım bir branch.

Dil henüz büyük ölçekli production ortamlarında kullanılmaya hazır değil. Ancak bu seviyeye getirmek amacıyla geliştirmeye devam ediyorum.

Dil tamamlandığında üç farklı backend sunmayı planlıyorum: **LLVM, LLVM JIT ve C**.

Dili daha yakından incelemek için `example.nida` dosyasını okuyabilirsiniz. Ayrıca `test/codes` altında daha fazla Nida kodu örneği bulunuyor.

Nidavellir'i kendiniz de test edebilirsiniz. Python ile çalışıyor ve herhangi bir dış bağımlılığı bulunmuyor. Ancak dil hâlâ deneysel aşamada olduğu için beklediğiniz sonuçları vermeyebilir; yazdığınız bazı kodlar henüz çalışmayabilir.

Şimdilik bir web sitesi yok. README ise İngilizce.
