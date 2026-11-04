"""Fictional names: common Armenian given names and surnames, Latin and Armenian script."""
from __future__ import annotations

GIVEN_M = [("Ara", "Արա"), ("Armen", "Արմեն"), ("Gevorg", "Գևորգ"), ("Hovhannes", "Հովհաննես"), ("Tigran", "Տիգրան"),
           ("Karen", "Կարեն"), ("Davit", "Դավիթ"), ("Narek", "Նարեկ"), ("Sargis", "Սարգիս"), ("Vahe", "Վահե"),
           ("Levon", "Լևոն"), ("Samvel", "Սամվել"), ("Artur", "Արթուր"), ("Suren", "Սուրեն"), ("Vardan", "Վարդան"),
           ("Hayk", "Հայկ"), ("Aram", "Արամ"), ("Rafayel", "Ռաֆայել")]
GIVEN_F = [("Anna", "Աննա"), ("Mariam", "Մարիամ"), ("Lilit", "Լիլիթ"), ("Hasmik", "Հասմիկ"), ("Gohar", "Գոհար"),
           ("Tatevik", "Տաթևիկ"), ("Emma", "Էմմա"), ("Nare", "Նարե"), ("Armine", "Արմինե"), ("Karine", "Կարինե"),
           ("Lusine", "Լուսինե"), ("Satenik", "Սաթենիկ")]
SURNAMES = [("Avetisyan", "Ավետիսյան"), ("Petrosyan", "Պետրոսյան"), ("Hakobyan", "Հակոբյան"), ("Grigoryan", "Գրիգորյան"),
            ("Sargsyan", "Սարգսյան"), ("Harutyunyan", "Հարությունյան"), ("Mkrtchyan", "Մկրտչյան"), ("Ghazaryan", "Ղազարյան"),
            ("Vardanyan", "Վարդանյան"), ("Martirosyan", "Մարտիրոսյան"), ("Melikyan", "Մելիքյան"), ("Khachatryan", "Խաչատրյան"),
            ("Poghosyan", "Պողոսյան"), ("Manukyan", "Մանուկյան"), ("Danielyan", "Դանիելյան"), ("Hovhannisyan", "Հովհաննիսյան"),
            ("Gevorgyan", "Գևորգյան"), ("Karapetyan", "Կարապետյան"), ("Stepanyan", "Ստեփանյան"), ("Simonyan", "Սիմոնյան")]
COMPANY_WORDS = [("Ararat", "Արարատ"), ("Sevan", "Սևան"), ("Masis", "Մասիս"), ("Aragats", "Արագած"), ("Lori", "Լոռի"),
                 ("Shirak", "Շիրակ"), ("Syunik", "Սյունիք"), ("Dilijan", "Դիլիջան")]
COMPANY_KINDS = [("Trade", "Տրեյդ"), ("Market", "Մարկետ"), ("Service", "Սերվիս"), ("Food", "Ֆուդ")]


def person(rng) -> tuple[str, str]:
    given = rng.choice(GIVEN_M + GIVEN_F)
    surname = rng.choice(SURNAMES)
    return f"{given[0]} {surname[0]}", f"{surname[1]} {given[1]}"


def company(rng) -> tuple[str, str]:
    word, kind = rng.choice(COMPANY_WORDS), rng.choice(COMPANY_KINDS)
    return f"{word[0]} {kind[0]} LLC", f"{word[1]} {kind[1]} ՍՊԸ"
