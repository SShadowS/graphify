codeunit 60000 "X-File Publisher"
{
    [BusinessEvent(false)]
    procedure OnSomethingHappened(Param: Integer)
    begin
    end;
}

codeunit 60001 "X-File Target"
{
    procedure DoIt()
    begin
    end;
}
